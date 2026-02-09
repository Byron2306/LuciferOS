FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive

# Install required packages for live image building
RUN apt-get update \
  && apt-get install -y --no-install-recommends \ 
    live-build qemu-utils squashfs-tools genisoimage tar xz-utils wget ca-certificates sudo \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /work

# Default to a shell command so the container can be used interactively or run a build
ENTRYPOINT ["/bin/bash", "-lc"]
