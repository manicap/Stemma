"""Gunicorn načte tento soubor sám z pracovní složky /app."""

bind = "0.0.0.0:8000"
workers = 2
# Vlákna: dlouhá záloha nezablokuje ostatní uživatele a worker přitom dál
# hlásí, že žije.
worker_class = "gthread"
threads = 4
# Záloha o velikosti několika GB trvá na pomalém NASu desítky minut.
timeout = 3600
graceful_timeout = 25
worker_tmp_dir = "/dev/shm"
control_socket_disable = True
# Záznam přístupů se nevede: adresy obsahují hledaná jména.
errorlog = "-"
