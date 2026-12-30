#!/bin/sh
# Download the template, the list of projects that its owners publish, and each project's history.
# Anonymous, three at a time, and without file contents. Files are fetched later, only the ones that are needed.
cd "$(dirname "$0")/.." && mkdir -p data/repos && cd data || exit 1
export GIT_TERMINAL_PROMPT=0 GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_ASKPASS=true
[ -d template.git ] || git clone -q --bare https://github.com/scverse/cookiecutter-scverse template.git
[ -d ecosystem ] || git clone -q --depth 1 https://github.com/scverse/ecosystem-packages ecosystem
sed -n 's/^- url: https:\/\/github.com\///p' ecosystem/template-repos.yml | xargs -P 3 -I{} sh -c '
  d="repos/$(echo {} | tr / +).git"
  [ -d "$d" ] && exit 0
  sleep 1
  timeout 100 git clone -q --bare --single-branch --no-tags --filter=blob:none "https://github.com/{}" "$d.part" 2>/dev/null && mv "$d.part" "$d" || { rm -rf "$d.part"; echo "{}" >> failed.txt; }'
ls repos | wc -l
