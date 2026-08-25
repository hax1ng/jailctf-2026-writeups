FROM python:3.15-rc-slim-trixie@sha256:4c6413e9d36127c1322ef2e602b0a680dd726be10f9c2c3265b6928807810841 AS app

FROM pwn.red/jail
COPY --from=app / /srv
COPY --chmod=755 main.py /srv/app/run
COPY --chmod=444 flag.txt /srv/app/flag.txt
COPY --chmod=444 flags.py /srv/app/flags.py

RUN mv /srv/app/flag.txt /srv/flag-$(cat /dev/urandom | tr -cd 'a-f0-9' | head -c 32).txt
ENV JAIL_MEM=27M JAIL_TIME=60 JAIL_CONNS_PER_IP=2
