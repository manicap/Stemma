from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from common.choices import (
    AccessLevel,
    DatePrecision,
    Gender,
    VerificationStatus,
)
from events.models import Event, EventType, ParticipantRole
from events.services import EventInput, EventParticipantInput, create_event
from health.models import HealthRecord, HealthRecordType
from health.services import HealthRecordInput
from health.use_cases import (
    create_health_record,
    create_health_record_attachment,
    create_health_record_source,
)
from materials.choices import FileStatus, SourceSupport
from materials.models import (
    Attachment,
    AttachmentCategory,
    AttachmentRole,
    HealthRecordAttachment,
    HealthRecordSource,
    Source,
    SourceRole,
    SourceType,
)
from materials.services import AttachmentLinkInput, get_or_create_owned_vault
from materials.source_services import SourceLinkInput
from django.db.models import Q
from people.models import Person, Relationship, RelationshipType
from people.services import (
    PersonInput,
    RelationshipInput,
    create_person,
    create_relationship,
)


@dataclass(frozen=True, slots=True)
class _DemoPerson:
    """Demo osoba s neviditelným identifikačním klíčem.

    Klíč (``identity_key``) je uložený v ``Person.biography``, které se v UI
    nezobrazuje (jen v PDF exportu). ``legacy_marker`` slouží jen k dohledání
    záznamů z dřívější verze seedu (značka v poznámce); seed je při opakovaném
    spuštění převede na klíč a čitelný popis.
    """

    key: str
    first_name: str
    last_name: str
    gender: str
    access_level: str
    description: str

    @property
    def identity_key(self) -> str:
        return f"stemma-demo:{self.key}"

    @property
    def legacy_marker(self) -> str:
        return f"[stemma-demo:{self.key}]"


@dataclass(frozen=True, slots=True)
class _DemoLifeEvent:
    """Demo životní událost; dohledává se přes demo osobu, typ a roli."""

    person_key: str
    event_type_code: str
    role_code: str
    year: int
    month: int = 1
    day: int = 1
    # Událost jedné demo osoby je záměrně bez autora (smí ji smazat jen admin).
    authorless: bool = False


_DEMO_EDITOR_USERNAME = "stemma-demo-editor"
_DEMO_PEOPLE = (
    _DemoPerson(
        key="public",
        first_name="Anna",
        last_name="Nováková",
        gender=Gender.FEMALE,
        access_level=AccessLevel.PUBLIC,
        description="Ukázkový veřejný profil.",
    ),
    _DemoPerson(
        key="authenticated",
        first_name="Jan",
        last_name="Novák",
        gender=Gender.MALE,
        access_level=AccessLevel.AUTHENTICATED,
        description="Ukázkový profil pro přihlášené.",
    ),
    _DemoPerson(
        key="restricted",
        first_name="Klára",
        last_name="Svobodová",
        gender=Gender.FEMALE,
        access_level=AccessLevel.RESTRICTED,
        description="Ukázkový omezený profil.",
    ),
    _DemoPerson(
        key="derived:older",
        first_name="Josef",
        last_name="Dvořák",
        gender=Gender.MALE,
        access_level=AccessLevel.PUBLIC,
        description="Ukázková osoba pro test jmenovců (starší).",
    ),
    _DemoPerson(
        key="derived:younger",
        first_name="Josef",
        last_name="Dvořák",
        gender=Gender.MALE,
        access_level=AccessLevel.PUBLIC,
        description="Ukázková osoba pro test jmenovců (mladší).",
    ),
)
_DEMO_LIFE_EVENTS = (
    _DemoLifeEvent(
        person_key="derived:older",
        event_type_code="birth",
        role_code="born_person",
        year=1900,
    ),
    _DemoLifeEvent(
        person_key="derived:older",
        event_type_code="death",
        role_code="deceased_person",
        year=1980,
    ),
    _DemoLifeEvent(
        person_key="derived:younger",
        event_type_code="birth",
        role_code="born_person",
        year=1950,
        authorless=True,
    ),
)
# (typ vazby, person_a, person_b); u rodičovské vazby je person_a rodič.
_DEMO_RELATIONSHIPS = (
    ("biological_parent", "derived:older", "derived:younger"),
    ("biological_parent", "public", "derived:younger"),
    ("partner", "derived:older", "public"),
)
_LEGACY_DESCRIPTIONS = frozenset(
    {
        "Ukázkový veřejný profil.",
        "Ukázkový profil pro přihlášené.",
        "Ukázkový omezený profil.",
        "Starší ukázka odvozených životních údajů.",
        "Mladší ukázka odvozených životních údajů.",
    }
)
_DEMO_HEALTH_PERSON_KEY = "restricted"
_DEMO_HEALTH_RECORD_TYPE_CODE = "stemma_demo_checkup"
_DEMO_HEALTH_RECORD_NOTE = "Syntetická ukázka."
_LEGACY_HEALTH_RECORD_MARKER = "[stemma-demo-health:checkup]"
_DEMO_HEALTH_ACTOR_USERNAME = "stemma-demo-health-writer"
_DEMO_HEALTH_ACTOR_PERMISSIONS = (
    ("accounts", "user", "view_restricted_content"),
    ("health", "healthrecord", "add_healthrecord"),
    ("materials", "healthrecordattachment", "add_healthrecordattachment"),
    ("materials", "healthrecordsource", "add_healthrecordsource"),
)


def _find_demo_person(demo: _DemoPerson) -> Person | None:
    return (
        Person.objects.filter(biography=demo.identity_key).first()
        or Person.objects.filter(notes__contains=demo.legacy_marker).first()
    )


def _migrated_person_values(demo: _DemoPerson, person: Person) -> dict:
    """Změny, které převedou starší ukázku na klíč a čitelný popis."""

    values: dict[str, str] = {}
    if person.biography != demo.identity_key:
        values["biography"] = demo.identity_key
    if demo.legacy_marker in person.notes:
        remainder = person.notes.replace(demo.legacy_marker, "").strip()
        values["notes"] = (
            demo.description
            if remainder in _LEGACY_DESCRIPTIONS or not remainder
            else remainder
        )
    return values


def _find_demo_relationship(
    relationship_type: RelationshipType,
    person_a: Person,
    person_b: Person,
) -> Relationship | None:
    """Dohledá vazbu včetně archivovaných a smazaných (v koši)."""

    query = Q(person_a=person_a, person_b=person_b)
    if relationship_type.code == "partner":
        query |= Q(person_a=person_b, person_b=person_a)
    return Relationship.objects.filter(
        query, relationship_type=relationship_type
    ).first()


def _find_demo_health_record(person: Person) -> HealthRecord | None:
    return (
        HealthRecord.objects.filter(
            person=person,
            record_type__code=_DEMO_HEALTH_RECORD_TYPE_CODE,
        ).first()
        or HealthRecord.objects.filter(
            note__contains=_LEGACY_HEALTH_RECORD_MARKER
        ).first()
    )


def _seed_demo_health_data(*, person: Person) -> None:
    record_type, _ = HealthRecordType.objects.get_or_create(
        code=_DEMO_HEALTH_RECORD_TYPE_CODE,
        defaults={"name": "Preventivní péče"},
    )
    health_record = _find_demo_health_record(person)
    required_permissions = tuple(
        Permission.objects.get(
            content_type__app_label=app_label,
            content_type__model=model,
            codename=codename,
        )
        for app_label, model, codename in _DEMO_HEALTH_ACTOR_PERMISSIONS
    )
    user_model = get_user_model()
    seed_actor = user_model.objects.filter(
        username=_DEMO_HEALTH_ACTOR_USERNAME
    ).first()
    if seed_actor is None:
        seed_actor = user_model.objects.create_user(
            username=_DEMO_HEALTH_ACTOR_USERNAME,
        )
    elif (
        seed_actor.has_usable_password()
        or not seed_actor.is_active
        or seed_actor.is_staff
        or seed_actor.is_superuser
    ):
        raise CommandError(
            "Technický actor health ukázky existuje v neočekávaném stavu."
        )
    if (
        seed_actor.groups.exists()
        or seed_actor.user_permissions.exclude(
            pk__in=(permission.pk for permission in required_permissions)
        ).exists()
    ):
        raise CommandError(
            "Technický actor health ukázky má neočekávaná oprávnění."
        )
    seed_actor.user_permissions.add(*required_permissions)
    seed_actor_vault = get_or_create_owned_vault(owner=seed_actor)

    if health_record is None:
        health_record = create_health_record(
            data=HealthRecordInput(
                person=person,
                record_type=record_type,
                title="Preventivní prohlídka",
                description=(
                    "Syntetická ukázka read-only zdravotního detailu."
                ),
                provider_name="Ukázková rodinná ordinace",
                note=_DEMO_HEALTH_RECORD_NOTE,
                date_precision=DatePrecision.YEAR,
                start_year=2025,
                access_level=AccessLevel.RESTRICTED,
                verification_status=VerificationStatus.UNCONFIRMED,
            ),
            actor=seed_actor,
        )
    elif health_record.note != _DEMO_HEALTH_RECORD_NOTE:
        # Jen oprava čitelného textu starší ukázky (bez změny autora).
        HealthRecord.objects.filter(pk=health_record.pk).update(
            note=_DEMO_HEALTH_RECORD_NOTE
        )

    category, _ = AttachmentCategory.objects.get_or_create(
        code="stemma_demo_health_document",
        defaults={"name": "Ukázkový zdravotní dokument"},
    )
    attachment_role, _ = AttachmentRole.objects.get_or_create(
        code="stemma_demo_health_evidence",
        defaults={"name": "Lékařská zpráva"},
    )
    attachment, _ = Attachment.objects.get_or_create(
        storage_key="stemma-demo/health/preventive-checkup.pdf",
        defaults={
            "vault": seed_actor_vault,
            "category": category,
            "display_name": "Ukázková zpráva z prohlídky",
            "original_filename": "preventivni-prohlidka.pdf",
            "mime_type": "application/pdf",
            "size_bytes": 2048,
            "sha256": "d" * 64,
            "file_status": FileStatus.AVAILABLE,
            "access_level": AccessLevel.RESTRICTED,
        },
    )
    if attachment.vault_id != seed_actor_vault.pk:
        raise CommandError(
            "Ukázková zdravotní příloha má neočekávaného vlastníka."
        )
    if not HealthRecordAttachment.objects.filter(
        health_record=health_record,
        attachment=attachment,
        role=attachment_role,
    ).exists():
        create_health_record_attachment(
            health_record=health_record,
            data=AttachmentLinkInput(
                attachment=attachment,
                role=attachment_role,
                context_description=(
                    "Syntetická metadata bez fyzického souboru."
                ),
                access_level=AccessLevel.RESTRICTED,
            ),
            actor=seed_actor,
        )

    source_type, _ = SourceType.objects.get_or_create(
        code="stemma_demo_health_register",
        defaults={"name": "Ukázková zdravotní dokumentace"},
    )
    source_role, _ = SourceRole.objects.get_or_create(
        code="stemma_demo_health_source",
        defaults={"name": "Dokládá záznam"},
    )
    source, _ = Source.objects.get_or_create(
        external_identifier="stemma-demo-health-source",
        defaults={
            "source_type": source_type,
            "title": "Ukázková karta pacienta",
            "full_citation": "Syntetický ambulantní záznam, rok 2025.",
            "access_level": AccessLevel.RESTRICTED,
        },
    )
    if not HealthRecordSource.objects.filter(
        health_record=health_record,
        source=source,
        role=source_role,
    ).exists():
        create_health_record_source(
            health_record=health_record,
            data=SourceLinkInput(
                source=source,
                role=source_role,
                support_strength=SourceSupport.CONFIRMS,
                cited_part="Preventivní kontrola 2025",
                access_level=AccessLevel.RESTRICTED,
            ),
            actor=seed_actor,
        )


class Command(BaseCommand):
    help = (
        "Bezpečně doplní označené syntetické osoby a životní události "
        "pro lokální UI."
    )

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Pouze vypíše plán bez zápisu do databáze.",
        )

    def handle(self, *args, **options) -> None:
        if not settings.DEBUG:
            raise CommandError(
                "Ukázková data lze vytvořit pouze v lokálním režimu DEBUG."
            )

        dry_run = options["dry_run"]
        created_count = 0
        existing_count = 0
        created_event_count = 0
        existing_event_count = 0
        created_health_count = 0
        existing_health_count = 0
        updated_count = 0
        created_relationship_count = 0
        existing_relationship_count = 0

        editor = get_user_model().objects.filter(
            username=_DEMO_EDITOR_USERNAME
        ).first()
        if editor is None and not dry_run:
            raise CommandError(
                "Chybí demo účet Editora. Nejdříve spusťte "
                "bootstrap_demo_accounts."
            )

        with transaction.atomic():
            for demo in _DEMO_PEOPLE:
                person = _find_demo_person(demo)
                if person is not None:
                    existing_count += 1
                    values = _migrated_person_values(demo, person)
                    if not dry_run and values:
                        # Dev-only převod starší ukázky na klíč a čitelný text.
                        Person.objects.filter(pk=person.pk).update(**values)
                        updated_count += 1
                    continue
                if dry_run:
                    created_count += 1
                    continue
                create_person(
                    data=PersonInput(
                        first_name=demo.first_name,
                        last_name=demo.last_name,
                        gender=demo.gender,
                        notes=demo.description,
                        biography=demo.identity_key,
                        access_level=demo.access_level,
                        verification_status=VerificationStatus.UNCONFIRMED,
                    )
                )
                created_count += 1

            people_by_key = {
                demo.key: _find_demo_person(demo)
                for demo in _DEMO_PEOPLE
                if not dry_run
            }
            event_types = {
                event_type.code: event_type
                for event_type in EventType.objects.filter(
                    code__in={
                        item.event_type_code for item in _DEMO_LIFE_EVENTS
                    }
                )
            }
            roles = {
                role.code: role
                for role in ParticipantRole.objects.filter(
                    code__in={item.role_code for item in _DEMO_LIFE_EVENTS}
                )
            }
            if len(event_types) != 2 or len(roles) != 2:
                raise CommandError(
                    "Chybí systémové typy nebo role událostí. "
                    "Nejdříve spusťte migrace."
                )

            for demo_event in _DEMO_LIFE_EVENTS:
                demo_person = people_by_key.get(demo_event.person_key)
                existing = (
                    Event.objects.filter(
                        event_type=event_types[demo_event.event_type_code],
                        participants__person=demo_person,
                        participants__role=roles[demo_event.role_code],
                    ).first()
                    if demo_person is not None
                    else None
                )
                author = None if demo_event.authorless else editor
                if existing is not None:
                    existing_event_count += 1
                    if not dry_run and existing.archived_at is None and (
                        existing.deleted_at is None
                    ) and (
                        existing.title
                        or existing.created_by_id
                        != (author.pk if author else None)
                    ):
                        # Dev-only oprava názvu a autora starší ukázky.
                        Event.objects.filter(pk=existing.pk).update(
                            title="", created_by=author
                        )
                        updated_count += 1
                    continue
                if dry_run:
                    created_event_count += 1
                    continue
                create_event(
                    data=EventInput(
                        event_type=event_types[
                            demo_event.event_type_code
                        ],
                        date_precision=DatePrecision.EXACT,
                        start_year=demo_event.year,
                        start_month=demo_event.month,
                        start_day=demo_event.day,
                        access_level=AccessLevel.PUBLIC,
                        verification_status=(
                            VerificationStatus.UNCONFIRMED
                        ),
                    ),
                    participants=(
                        EventParticipantInput(
                            person=demo_person,
                            role=roles[demo_event.role_code],
                        ),
                    ),
                    require_complete=True,
                    created_by=author,
                )
                created_event_count += 1

            relationship_types = {
                item.code: item
                for item in RelationshipType.objects.filter(
                    code__in={code for code, _a, _b in _DEMO_RELATIONSHIPS}
                )
            }
            for type_code, key_a, key_b in _DEMO_RELATIONSHIPS:
                relationship_type = relationship_types.get(type_code)
                person_a = people_by_key.get(key_a)
                person_b = people_by_key.get(key_b)
                if relationship_type is None and not dry_run:
                    raise CommandError(
                        "Chybí systémové typy vazeb. Nejdříve spusťte migrace."
                    )
                if (
                    relationship_type is not None
                    and person_a is not None
                    and person_b is not None
                    and _find_demo_relationship(
                        relationship_type, person_a, person_b
                    )
                    is not None
                ):
                    # Existuje (i v archivu nebo v koši): seed ji nechá být.
                    existing_relationship_count += 1
                    continue
                created_relationship_count += 1
                if dry_run:
                    continue
                create_relationship(
                    data=RelationshipInput(
                        relationship_type=relationship_type,
                        person_a=person_a,
                        person_b=person_b,
                    ),
                    created_by=editor,
                )

            if not dry_run:
                health_person = people_by_key[_DEMO_HEALTH_PERSON_KEY]
                if _find_demo_health_record(health_person) is not None:
                    existing_health_count += 1
                else:
                    created_health_count += 1
                _seed_demo_health_data(person=health_person)
            else:
                created_health_count += 1

            if dry_run:
                transaction.set_rollback(True)

        mode = "Plán" if dry_run else "Hotovo"
        self.stdout.write(
            self.style.SUCCESS(
                f"{mode}: osoby nové {created_count}, "
                f"osoby existující {existing_count}; "
                f"události nové {created_event_count}, "
                f"události existující {existing_event_count}; "
                f"vazby nové {created_relationship_count}, "
                f"vazby existující {existing_relationship_count}; "
                f"health ukázky nové {created_health_count}, "
                f"health ukázky existující {existing_health_count}; "
                f"opraveno {updated_count}."
            )
        )
