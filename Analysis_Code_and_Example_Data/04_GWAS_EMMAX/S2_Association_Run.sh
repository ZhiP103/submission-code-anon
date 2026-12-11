#!/usr/bin/env bash

# Linux only, x86_64.
# EMMAX (Kang et al., 2010) linear mixed model with Q and K as covariates.
# K: Balding-Nichols kinship matrix as random effect. Q: PC1-PC3 from S1 as fixed effects.
# Requires emmax-intel64 and emmax-kin-intel64 in data/, run chmod +x on both.

set -euo pipefail

BASE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="${BASE}/data"
WORK_DIR="${BASE}/work"
RESULT_DIR="${BASE}/results"

EMMAX="${DATA_DIR}/emmax-intel64"
EMMAX_KIN="${DATA_DIR}/emmax-kin-intel64"

PHE_DIR="${DATA_DIR}/phenotypes"
TPED="${WORK_DIR}/emmax_in.tped"
Q_FILE="${WORK_DIR}/q_matrix.txt"

PS_DIR="${RESULT_DIR}/ps"
REML_DIR="${RESULT_DIR}/reml"

mkdir -p "${PS_DIR}" "${REML_DIR}"

if [[ ! -s "${TPED}" ]]; then
    echo "missing ${TPED}, run S1_Genotype_Filtering.sh first"
    exit 1
fi

if [[ ! -s "${Q_FILE}" ]]; then
    echo "missing ${Q_FILE}, run S1_Genotype_Filtering.sh first"
    exit 1
fi

KIN=""
for candidate in "${WORK_DIR}/emmax_in.aBN.kinf" "${WORK_DIR}/emmax_in.BN.kinf"; do
    if [[ -s "${candidate}" ]]; then
        KIN="${candidate}"
        break
    fi
done

if [[ -z "${KIN}" ]]; then
    echo "== kinship matrix"
    ( cd "${WORK_DIR}" && "${EMMAX_KIN}" -v -s -h -d 10 emmax_in )
    for candidate in "${WORK_DIR}/emmax_in.aBN.kinf" "${WORK_DIR}/emmax_in.BN.kinf"; do
        if [[ -s "${candidate}" ]]; then
            KIN="${candidate}"
            break
        fi
    done
fi

if [[ -z "${KIN}" ]]; then
    echo "kinship matrix not produced"
    exit 1
fi

shopt -s nullglob
phe_files=("${PHE_DIR}"/*.phe "${PHE_DIR}"/*.txt)
shopt -u nullglob

if [[ ${#phe_files[@]} -eq 0 ]]; then
    echo "no phenotype file in ${PHE_DIR}"
    exit 1
fi

for phe in "${phe_files[@]}"; do
    id="$(basename "${phe}")"
    id="${id%.*}"

    "${EMMAX}" -t "${WORK_DIR}/emmax_in" \
               -k "${KIN}" \
               -c "${Q_FILE}" \
               -p "${phe}" \
               -o "${PS_DIR}/${id}.obs"

    if [[ ! -s "${PS_DIR}/${id}.obs.ps" ]]; then
        echo "failed ${id}"
        exit 1
    fi

    if [[ -e "${PS_DIR}/${id}.obs.reml" ]]; then
        mv "${PS_DIR}/${id}.obs.reml" "${REML_DIR}/"
    fi

    echo "${id}  $(wc -l < "${PS_DIR}/${id}.obs.ps") variants"
done

echo "kinship   : ${KIN}"
echo "q matrix  : ${Q_FILE}"
echo "results   : ${PS_DIR}"
