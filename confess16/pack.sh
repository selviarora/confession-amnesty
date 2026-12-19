#!/usr/bin/env bash
# bash pack.sh -> confess16/confess16_pod.tgz (untar in /workspace). needs no other file from the repo.
cd "$(dirname "$0")/.." && tar czf confess16/confess16_pod.tgz --no-xattrs --exclude "acts*.npz" --exclude "__pycache__" $(sed 's/#.*//' confess16/files.txt) && tar tzf confess16/confess16_pod.tgz | wc -l && ls -la confess16/confess16_pod.tgz
