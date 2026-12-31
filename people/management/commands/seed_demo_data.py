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
from places.choices import GraveSiteStatus
from places.models import (
    GraveSite,
    GraveSiteType,
    PersonGraveSite,
    PersonGraveSiteRole,
    Place,
    PlaceType,
    Residence,
    ResidenceType,
)
from places.place_services import PlaceInput, create_place
from places.services import (
    GraveSiteInput,
    PersonGraveSiteInput,
    ResidenceInput,
    create_grave_site,
    create_person_grave_site,
    create_residence,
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


@dataclass(frozen=True, slots=True)
class _DemoFamilyEvent:
    """Demo událost více osob; dohledává se přes typ a hlavní osoby."""

    event_type_code: str
    year: int
    # (osoba, role); první ``principal_count`` osob je hlavních.
    participants: tuple[tuple[str, str], ...]
    principal_count: int = 1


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
    _DemoPerson(
        key="former-spouse",
        first_name="Marie",
        last_name="Novotná",
        gender=Gender.FEMALE,
        access_level=AccessLevel.PUBLIC,
        description="Ukázka bývalého manželství.",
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
_DEMO_FAMILY_EVENTS = (
    _DemoFamilyEvent(
        "marriage",
        1948,
        (
            ("derived:older", "spouse"),
            ("public", "spouse"),
            ("authenticated", "witness"),
        ),
        principal_count=2,
    ),
    _DemoFamilyEvent(
        "baptism",
        1950,
        (
            ("derived:younger", "baptized_person"),
            ("authenticated", "godparent"),
        ),
    ),
    _DemoFamilyEvent(
        "marriage",
        1955,
        (("authenticated", "spouse"), ("former-spouse", "spouse")),
        principal_count=2,
    ),
    _DemoFamilyEvent(
        "divorce",
        1965,
        (("authenticated", "spouse"), ("former-spouse", "spouse")),
        principal_count=2,
    ),
)
# (typ vazby, person_a, person_b); u rodičovské vazby je person_a rodič.
_DEMO_RELATIONSHIPS = (
    ("biological_parent", "derived:older", "derived:younger"),
    ("biological_parent", "public", "derived:younger"),
    ("partner", "derived:older", "public"),
    ("sibling", "public", "authenticated"),
)
# (název, typ, nadřazené místo); nadřazené místo je v seznamu vždy dřív.
_DEMO_PLACES = (
    ("Středočeský kraj", "region", None),
    ("Okres Kolín", "district", "Středočeský kraj"),
    ("Kolín", "municipality", "Okres Kolín"),
    ("Městský hřbitov Kolín", "cemetery", "Kolín"),
)
# (osoba, typ bydliště, místo, adresa, od roku, do roku)
_DEMO_RESIDENCES = (
    ("derived:older", "primary_residence", "Kolín", "Husova 12", 1925, 1980),
    ("public", "primary_residence", "Kolín", "Husova 12", 1948, 1990),
)
_DEMO_CEMETERY = "Městský hřbitov Kolín"
# (osoba, role) u jednoho společného hrobu.
_DEMO_GRAVE_PEOPLE = (
    ("derived:older", "buried"),
    ("public", "commemorated"),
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
    if relationship_type.is_symmetric:
        query |= Q(person_a=person_b, person_b=person_a)
    return Relationship.objects.filter(
        query, relationship_type=relationship_type
    ).first()


def _seed_demo_family_events(
    *, people: dict, editor, dry_run: bool
) -> list[int]:
    """Doplň sňatky, rozvod a křest; vrať [nové, existující].

    Událost se dohledá i v archivu a v koši a seed ji nechá být.
    """

    codes = {item.event_type_code for item in _DEMO_FAMILY_EVENTS}
    role_codes = {
        code for item in _DEMO_FAMILY_EVENTS for _key, code in item.participants
    }
    event_types = {
        item.code: item for item in EventType.objects.filter(code__in=codes)
    }
    roles = {
        item.code: item
        for item in ParticipantRole.objects.filter(code__in=role_codes)
    }
    if set(event_types) != codes or set(roles) != role_codes:
        raise CommandError(
            "Chybí systémové typy nebo role událostí. "
            "Nejdříve spusťte migrace."
        )
    if dry_run:
        return [len(_DEMO_FAMILY_EVENTS), 0]

    counts = [0, 0]
    for item in _DEMO_FAMILY_EVENTS:
        existing = Event.objects.filter(
            event_type=event_types[item.event_type_code]
        )
        for key, role_code in item.participants[: item.principal_count]:
            existing = existing.filter(
                participants__person=people[key],
                participants__role=roles[role_code],
            )
        if existing.exists():
            counts[1] += 1
            continue
        create_event(
            data=EventInput(
                event_type=event_types[item.event_type_code],
                date_precision=DatePrecision.YEAR,
                start_year=item.year,
                access_level=AccessLevel.PUBLIC,
                verification_status=VerificationStatus.UNCONFIRMED,
            ),
            participants=tuple(
                EventParticipantInput(person=people[key], role=roles[role_code])
                for key, role_code in item.participants
            ),
            require_complete=True,
            created_by=editor,
        )
        counts[0] += 1
    return counts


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


def _lookup_by_code(model, codes) -> dict:
    found = {item.code: item for item in model.objects.filter(code__in=codes)}
    if set(found) != set(codes):
        raise CommandError(
            "Chybí systémové typy míst, bydlišť nebo hrobů. "
            "Nejdříve spusťte migrace."
        )
    return found


def _seed_demo_places(*, people: dict, editor, dry_run: bool) -> list[int]:
    """Doplň místa, bydliště a společný hrob; vrať [nové, existující].

    Záznamy se dohledávají podle autora (demo Editor) včetně archivovaných a
    smazaných, takže je opakované spuštění nemění ani nezdvojí.
    """

    counts = [0, 0]
    place_types = _lookup_by_code(
        PlaceType, {code for _name, code, _parent in _DEMO_PLACES}
    )
    residence_types = _lookup_by_code(
        ResidenceType, {item[1] for item in _DEMO_RESIDENCES}
    )
    roles = _lookup_by_code(
        PersonGraveSiteRole, {code for _key, code in _DEMO_GRAVE_PEOPLE}
    )
    grave_types = _lookup_by_code(GraveSiteType, {"grave"})
    if dry_run:
        # Bez účtu Editora ještě žádný demo záznam existovat nemůže.
        existing = (
            Place.objects.filter(
                created_by=editor,
                name__in=[item[0] for item in _DEMO_PLACES],
            ).count()
            + Residence.objects.filter(
                created_by=editor, address_text="Husova 12"
            ).count()
            + GraveSite.objects.filter(
                created_by=editor, cemetery_name=_DEMO_CEMETERY
            ).count()
            if editor is not None
            else 0
        )
        total = len(_DEMO_PLACES) + len(_DEMO_RESIDENCES) + 1
        return [max(total - existing, 0), existing]

    places: dict[str, Place] = {}
    for name, type_code, parent in _DEMO_PLACES:
        place = Place.objects.filter(
            name=name, place_type=place_types[type_code], created_by=editor
        ).first()
        counts[0 if place is None else 1] += 1
        places[name] = place or create_place(
            data=PlaceInput(
                name=name,
                place_type=place_types[type_code],
                parent=places.get(parent),
                country="Česko",
            ),
            created_by=editor,
        )

    for key, type_code, place, address, start, end in _DEMO_RESIDENCES:
        exists = Residence.objects.filter(
            person=people[key],
            residence_type=residence_types[type_code],
            created_by=editor,
        ).exists()
        counts[int(exists)] += 1
        if not exists:
            create_residence(
                data=ResidenceInput(
                    person=people[key],
                    residence_type=residence_types[type_code],
                    place=places[place],
                    address_text=address,
                    date_precision=DatePrecision.RANGE,
                    start_year=start,
                    end_year=end,
                ),
                created_by=editor,
            )

    grave_site = GraveSite.objects.filter(
        cemetery_name=_DEMO_CEMETERY, created_by=editor
    ).first()
    counts[0 if grave_site is None else 1] += 1
    if grave_site is None:
        grave_site = create_grave_site(
            data=GraveSiteInput(
                grave_site_type=grave_types["grave"],
                status=GraveSiteStatus.EXISTING,
                place=places[_DEMO_CEMETERY],
                cemetery_name=_DEMO_CEMETERY,
                section="B",
                row="4",
                grave_number="27",
            ),
            created_by=editor,
        )
    for key, role_code in _DEMO_GRAVE_PEOPLE:
        if not PersonGraveSite.objects.filter(
            person=people[key], grave_site=grave_site, role=roles[role_code]
        ).exists():
            create_person_grave_site(
                data=PersonGraveSiteInput(
                    person=people[key],
                    grave_site=grave_site,
                    role=roles[role_code],
                ),
                created_by=editor,
            )
    return counts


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

            created, existing = _seed_demo_family_events(
                people=people_by_key,
                editor=editor,
                dry_run=dry_run,
            )
            created_event_count += created
            existing_event_count += existing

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

            created_place_count, existing_place_count = _seed_demo_places(
                people=people_by_key,
                editor=editor,
                dry_run=dry_run,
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
                f"místa, bydliště a hroby nové {created_place_count}, "
                f"místa, bydliště a hroby existující {existing_place_count}; "
                f"health ukázky nové {created_health_count}, "
                f"health ukázky existující {existing_health_count}; "
                f"opraveno {updated_count}."
            )
        )
