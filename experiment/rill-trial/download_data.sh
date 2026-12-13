#!/bin/bash
# Downloads the SBA 7(a) loan files (U.S. Government Works) from the SBA open data site into project/data/.
# Source page: https://data.sba.gov/dataset/7a-504-foia   Snapshot used here: as of 2026-09-30. About 445 MB.
set -e
mkdir -p "$(dirname "$0")/project/data" && cd "$(dirname "$0")/project/data"
BASE=https://data.sba.gov/sites/default/files/uploaded_resources
for f in FOIA_7a_FY2010_FY2019_asof_260930.csv FOIA_7a_FY2020_Present_asof_260930.csv 7a_504_foia_data_dictionary.xlsx; do
  [ -f "$f" ] || curl -sSL -A "Mozilla/5.0" -o "$f" "$BASE/$f"
done
ls -l
