#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# 00b_download_electoral_data.sh
# Re-downloads every raw electoral file used by scripts 30-41 (data_raw/ is
# gitignored). Idempotent: existing files are skipped.
#   bash src/00b_download_electoral_data.sh bologna|milano|modena|all
# ---------------------------------------------------------------------------
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WHAT="${1:-all}"

# ── Bologna (OpenDataSoft) ──────────────────────────────────────────────────
bologna() {
  local D="$ROOT/data_raw/elezioni"; mkdir -p "$D"; cd "$D"
  local API="https://opendata.comune.bologna.it/api/explore/v2.1/catalog/datasets/%s/exports/csv?delimiter=%%3B"
  while read -r ds name; do
    [ -f "$name" ] && continue
    curl -s -o "$name" "$(printf "$API" "$ds")" && echo "ok $name"
  done <<'EOF'
elezioni-europee-1994-preferenze-alle-liste europee1994_liste.csv
elezioni-europee-1999-preferenze-alle-liste europee1999_liste.csv
elezioni-europee-2009-preferenze-alle-liste europee2009_liste.csv
elezioni-europee-2014-preferenze-alle-liste europee2014_liste.csv
elezioni-europee-2019-preferenze-alle-liste europee2019_liste.csv
elezioni-europee-2024-preferenze-alle-liste europee2024_liste.csv
elezioni-politiche-1996-voti-liste-camera-dei-deputati-proporzionale politiche1996_camera.csv
elezioni-politiche-2001-voti-liste-camera-dei-deputati-proporzionale politiche2001_camera.csv
elezioni-politiche-2006-voti-liste-senato-della-repubblica politiche2006_senato.csv
elezioni-politiche-2008-voti-liste-camera-dei-deputati politiche2008_camera.csv
elezioni-politiche-2013-voti-liste-camera-dei-deputati politiche2013_camera.csv
elezioni-politiche-2018-voti-liste-camera-dei-deputati-collegio-n-6 politiche2018_c6.csv
elezioni-politiche-2018-voti-liste-camera-dei-deputati-collegio-n-7 politiche2018_c7.csv
elezioni-amministrative-1995-voti-alle-liste-per-il-consiglio-comunale amministrative1995_liste.csv
elezioni-amministrative-1999-voti-alle-liste-per-il-consiglio-comunale amministrative1999_liste.csv
elezioni-amministrative-2004-voti-alle-liste-per-il-consiglio-comunale amministrative2004_liste.csv
elezioni-amministrative-2009-voti-alle-liste-per-il-consiglio-comunale amministrative2009_liste.csv
elezioni-amministrative-2011-consiglio amministrative2011_liste.csv
elezioni-amministrative-2016-voti-alle-liste-per-il-consiglio-comunale amministrative2016_liste.csv
elezioni-amministrative-2021-voti-alle-liste-per-il-consiglio-comunale amministrative2021_liste.csv
elezioni-regionali-26-gennaio-2020-voti-alle-liste regionali2020_liste.csv
elezioni-regionali-2024-voti-liste regionali2024_liste.csv
elezioni-amministrative-1999-affluenza-consiglio-comunale amministrative1999_affluenza.csv
elezioni-amministrative-2004-affluenza-consiglio-comunale amministrative2004_affluenza.csv
elezioni-amministrative-2009-affluenza amministrative2009_affluenza.csv
elezioni-amministrative-2011-affluenza amministrative2011_affluenza.csv
elezioni-amministrative-2021-affluenza amministrative2021_affluenza.csv
elezioni-europee-2009-dati-affluenza europee2009_affluenza.csv
elezioni-europee-2014-dati-affluenza europee2014_affluenza.csv
elezioni-europee-2019-dati-affluenza europee2019_affluenza.csv
elezioni-europee-2024-dati-affluenza europee2024_affluenza.csv
elezioni-politiche-2001-affluenza-votanti-camera-dei-deputati-proporzionale politiche2001_affluenza.csv
elezioni-politiche-2006-affluenza-votanti-camera-dei-deputati politiche2006_affluenza.csv
elezioni-politiche-2008-affluenza-votanti-camera-dei-deputati politiche2008_affluenza.csv
elezioni-politiche-2013-affluenza-votanti-camera-dei-deputati politiche2013_affluenza.csv
elezioni-politiche-2022-affluenza politiche2022_affluenza.csv
referendum-2025-quesito-1-affluenza referendum2025_affluenza.csv
elezioni-amministrative-2021-seggi-elettorali seggi2021.csv
EOF
}

# ── Milano (CKAN; many CSVs are ZIPs with a .csv extension, latin-1) ────────
milano() {
  local D="$ROOT/data_raw/milano/elezioni"; mkdir -p "$D"; cd "$D"
  dl() { local url="$1" out="$2" tmp
    [ -f "$out" ] && return
    tmp=$(mktemp); curl -sL -o "$tmp" "$url"
    if file "$tmp" | grep -q Zip; then
      local d; d=$(mktemp -d); unzip -o -q "$tmp" -d "$d"
      mv "$(ls "$d"/*.csv | head -1)" "$out"; rm -rf "$d" "$tmp"
    else mv "$tmp" "$out"; fi
    echo "ok $out"; }
  # resource URLs resolved via package_show at download time
  while read -r ds out; do
    [ -f "$out" ] && continue
    url=$(curl -sL "https://dati.comune.milano.it/api/3/action/package_show?id=$ds" \
      | python3 -c "import json,sys
for r in json.load(sys.stdin)['result']['resources']:
    if r['format']=='CSV': print(r['url']); break")
    dl "$url" "$out"
  done <<'EOF'
ds1124_elezioni-del-parlamento-europeo-1979-voti-di-lista-per-sezi milano_eu1979_liste.csv
ds1128_elezioni-del-parlamento-europeo-1984-voti-di-lista-per-sezi milano_eu1984_liste.csv
ds1132_elezioni-del-parlamento-europeo-1989-voti-di-lista-per-sezi milano_eu1989_liste.csv
ds1141_elezioni-del-parlamento-europeo-1994-voti-di-lista-per-sezi milano_eu1994_liste.csv
ds1150_elezioni-del-parlamento-europeo-1999-voti-di-lista-per-sezi milano_eu1999_liste.csv
ds1158_elezioni-del-parlamento-europeo-2004-voti-di-lista-per-sezi milano_eu2004_liste.csv
ds1167_elezioni-del-parlamento-europeo-2009-voti-di-lista-per-sezi milano_eu2009_liste.csv
ds1182_elezioni-del-parlamento-europeo-2014-voti-di-lista-per-sezi milano_eu2014_liste.csv
ds1194_elezioni-del-parlamento-europeo-2019-voti-di-lista-per-sezi milano_eu2019_liste.csv
ds2747_elezioni-del-parlamento-europeo-2024-voti-di-lista-per-sezi milano_eu2024_liste.csv
ds1123_elezioni-politiche-1979--camera-voti-di-lista-per-sezione milano_pol1979_camera.csv
ds1127_elezioni-politiche-1983--camera-voti-di-lista-per-sezione milano_pol1983_camera.csv
ds1131_elezioni-politiche-1987--camera-voti-di-lista-per-sezione milano_pol1987_camera.csv
ds1135_elezioni-politiche-1992--camera-voti-di-lista-per-sezione milano_pol1992_camera.csv
ds1140_elezioni-politiche-1994--camera--quota-proporzionale-voti-d milano_pol1994_camera_prop.csv
ds1146_elezioni-politiche-1996--camera--quota-proporzionale-voti-d milano_pol1996_camera_prop.csv
ds1155_elezioni-politiche-2001--camera--quota-proporzionale-voti-d milano_pol2001_camera_prop.csv
ds1162_elezioni-politiche-2006--camera-voti-di-lista-per-sezione milano_pol2006_camera.csv
ds1166_elezioni-politiche-2008--camera-voti-di-lista-per-sezione milano_pol2008_camera.csv
ds1179_elezioni-politiche-2013--camera-voti-di-lista-per-sezione milano_pol2013_camera.csv
ds1191_elezioni-politiche-2018--camera--liste-nel-collegio-uninomi milano_pol2018_camera.csv
ds1990-elezioni-politiche-2022--camera--liste-nel-collegio-uninomi milano_pol2022_camera.csv
ds1126_elezioni-comunali-1980--consiglio-comunale-voti-di-lista-pe milano_com1980_liste.csv
ds1130_elezioni-comunali-1985--consiglio-comunale-voti-di-lista-pe milano_com1985_liste.csv
ds1134_elezioni-comunali-1990--consiglio-comunale-voti-di-lista-pe milano_com1990_liste.csv
ds1137_elezioni-comunali-1993--consiglio-comunale-voti-di-lista-pe milano_com1993_liste.csv
ds1148_elezioni-comunali-1997--consiglio-comunale-voti-di-lista-pe milano_com1997_liste.csv
ds1157_elezioni-comunali-2001--consiglio-comunale-voti-di-lista-pe milano_com2001_liste.csv
ds1164_elezioni-comunali-2006--consiglio-comunale-voti-di-lista-pe milano_com2006_liste.csv
ds1174_elezioni-comunali-2011--consiglio-comunale-voti-di-lista-pe milano_com2011_liste.csv
ds1184_elezioni-comunali-2016--consiglio-comunale-voti-di-lista-pe milano_com2016_liste.csv
ds1629_elezioni-comunali-2021--consiglio-comunale-voti-di-lista-per-sezione milano_com2021_liste.csv
ds1125_elezioni-regionali-1980--consiglio-regionale-voti-di-lista- milano_reg1980_liste.csv
ds1129_elezioni-regionali-1985--consiglio-regionale-voti-di-lista- milano_reg1985_liste.csv
ds1133_elezioni-regionali-1990--consiglio-regionale-voti-di-lista- milano_reg1990_liste.csv
ds1143_elezioni-regionali-1995--liste-provinciali-voti-di-lista-pe milano_reg1995_liste.csv
ds1152_elezioni-regionali-2000--liste-provinciali-voti-di-lista-pe milano_reg2000_liste.csv
ds1160_elezioni-regionali-2005--liste-provinciali-voti-di-lista-pe milano_reg2005_liste.csv
ds1172_elezioni-regionali-2010--liste-provinciali-voti-di-lista-pe milano_reg2010_liste.csv
ds1181_elezioni-regionali-2013--liste-provinciali-voti-di-lista-pe milano_reg2013_liste.csv
ds1193_elezioni-regionali-2018--liste-provinciali-voti-di-lista-pe milano_reg2018_liste.csv
ds2207_elezioni-regionali-2023-liste-circoscrizionali-voti-lista milano_reg2023_liste.csv
ds2741-elezioni-europee-2024-abbinamenti-dei-civici-alle-sezioni-elettorali milano_civici_sezioni_2024.csv
EOF
  # geocoded civic numbers (ds634) -> data_raw/milano/civici_coordinate.csv
  if [ ! -f "$ROOT/data_raw/milano/civici_coordinate.csv" ]; then
    url=$(curl -sL "https://dati.comune.milano.it/api/3/action/package_show?id=ds634-numeri-civici-coordinate" \
      | python3 -c "import json,sys
for r in json.load(sys.stdin)['result']['resources']:
    if r['format']=='CSV': print(r['url']); break")
    dl "$url" "$ROOT/data_raw/milano/civici_coordinate.csv"
  fi
}

# ── Modena (GeoServer WFS; NB: the "europee 2014" layer duplicates 2009) ────
modena() {
  local D="$ROOT/data_raw/emilia/modena"; mkdir -p "$D"; cd "$D"
  local G="https://geonext.comune.modena.it/geoservernext"
  local W="service=WFS&version=1.3.0&request=GetFeature&outputformat=csv"
  dl()  { [ -f "$2" ] && return
          curl -sL -o "$2" "$G/Modena/$1_preview/wfs?$W&typename=$3:$1_preview" \
            && echo "ok $2"; }
  dla() { [ -f "$2" ] && return
          curl -sL -o "$2" "$G/Modena/$1_preview/wfs?$W&typename=Modena:$1_preview&CQL_FILTER=COD_ELEZIONE=%27$3%27" \
            && echo "ok $2"; }
  dl Risultati_di_lista_delle_elezioni_amministrative_del_2009 modena_com2009_liste.csv Modena
  dl Risultati_di_lista_delle_elezioni_amministrative_del_2014 modena_com2014_liste.csv Modena
  dl Risultati_di_lista_delle_elezioni_amministrative_del_2019 modena_com2019_liste.csv Modena
  dl Risultati_di_lista_delle_elezioni_comunali_del_2024 modena_com2024_liste.csv Modena_public
  dl Risultati_delle_elezioni_europee_anno_2009 modena_eu2009_liste.csv Modena
  dl Risultati_delle_elezioni_europee_anno_2019 modena_eu2019_liste.csv Modena
  dl Risultati_di_lista_delle_elezioni_europee_del_2024 modena_eu2024_liste.csv Modena_public
  dl Risultati_di_lista_delle_elezioni_regionali_del_2010 modena_reg2010_liste.csv Modena
  dl Risultati_di_lista_delle_elezioni_regionali_del_2014 modena_reg2014_liste.csv Modena
  dl Risultati_di_lista_delle_elezioni_regionali_del_2020 modena_reg2020_liste.csv Modena
  dl Risultati_di_lista_delle_elezioni_regionali_del_2024 modena_reg2024_liste.csv Modena_public
  dl Risultati_elettorali_della_camera_dei_deputati_nel_2008 modena_pol2008_camera.csv Modena
  dl Risultati_elettorali_della_camera_dei_deputati_nel_2013 modena_pol2013_camera.csv Modena
  dl Risultati_elettorali_della_camera_dei_deputati_nel_2018_PLURINOMINALE modena_pol2018_camera.csv Modena
  dl Risultati_camera_plurinominale_2022 modena_pol2022_camera.csv Modena
  dl Indirizzario_delle_sezioni_elettorali modena_indirizzario_sezioni.csv Modena
  dla Affluenze_e_risultati_elettorali_delle_elezioni_politiche_nell_anno_2008 modena_pol2008_affluenza.csv POL_08
  dla Affluenze_e_risultati_elettorali_delle_elezioni_amministrative_2009 modena_com2009_affluenza.csv COM_09
  dla Affluenze_e_risultati_elettorali_delle_elezioni_europee_2009 modena_eu2009_affluenza.csv EUR_14
  dla Affluenze_e_risultati_elettorali_delle_elezioni_regionali_2010 modena_reg2010_affluenza.csv REG_10
  dla Affluenze_e_risultati_elettorali_delle_elezioni_politiche_nell_anno_2013 modena_pol2013_affluenza.csv POL_13_CAM
  dla Affluenze_e_risultati_elettorali_delle_elezioni_amministrative_2014 modena_com2014_affluenza.csv COM_14
  dla Affluenze_e_risultati_elettorali_delle_elezioni_regionali_2014 modena_reg2014_affluenza.csv REG_14
  dla Affluenze_e_risultati_elettorali_delle_elezioni_politiche_nell_anno_2018 modena_pol2018_affluenza.csv POL_18
  dla Affluenze_e_risultati_elettorali_delle_elezioni_amministrative_2019 modena_com2019_affluenza.csv COM_19
  dla Affluenze_e_risultati_elettorali_delle_elezioni_europee_2019 modena_eu2019_affluenza.csv EUR_2019
  dla Affluenze_e_risultati_elettorali_delle_elezioni_regionali_2020 modena_reg2020_affluenza.csv REG_20
  dla Affluenze_e_risultati_elettorali_delle_elezioni_politiche__del__2022 modena_pol2022_affluenza.csv POL_CAM_22
  dla Affluenze_e_risultati_elettorali_delle_elezioni_amministrative_2024 modena_com2024_affluenza.csv COM_24
  dla Affluenze_e_risultati_elettorali_delle_elezioni_regionali_2024 modena_reg2024_affluenza.csv REG_24
  dla Affluenze_e_risultati_elettorali_delle_elezioni_europee_2024 modena_eu2024_affluenze.csv EUR_24
}

case "$WHAT" in
  bologna) bologna ;;
  milano)  milano ;;
  modena)  modena ;;
  all)     bologna; milano; modena ;;
  *) echo "uso: $0 bologna|milano|modena|all"; exit 1 ;;
esac
echo "done ($WHAT)"
