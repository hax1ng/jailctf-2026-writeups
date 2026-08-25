FROM gcc:16.1.0 AS builder
WORKDIR /opt
COPY readflag.c flag.txt .
RUN gcc -std=c23 -O2 -s -static -o readflag readflag.c

FROM rust@sha256:fcbb950e8fa0de7f8ada015ea78e97ad09fcc4120bf23485664e418e0ec5087b AS app
COPY --from=builder /opt/readflag /readflag
RUN apt update
RUN apt install python3 --yes
RUN chmod 111 /readflag

FROM pwn.red/jail
COPY --from=app / /srv
COPY --chmod=755 main.py /srv/app/run

ENV JAIL_MEM=60M JAIL_PIDS=45 JAIL_TIME=40 JAIL_CONNS_PER_IP=2 JAIL_TMP_SIZE=40M JAIL_ENV_RUSTUP_HOME=/usr/local/rustup JAIL_ENV_CARGO_HOME=/usr/local/cargo JAIL_ENV_PATH=/usr/local/cargo/bin:/usr/bin
