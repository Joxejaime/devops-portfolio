# Stands in for a new Ubuntu 24.04 server: systemd, sudo and Python, nothing else. Used by Molecule and by project 08's drill.
FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09
RUN apt-get update \
    && apt-get install --yes --no-install-recommends systemd systemd-sysv sudo python3 python3-apt \
    && rm -rf /var/lib/apt/lists/* /usr/sbin/policy-rc.d
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
