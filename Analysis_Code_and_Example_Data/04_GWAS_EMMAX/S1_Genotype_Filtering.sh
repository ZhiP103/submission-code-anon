#!/usr/bin/env bash

# Linux only, x86_64.
# SNP filtering with PLINK v1.90: MAF > 5%, missing rate < 10%.
# Q matrix for EMMAX covariates: PC1-PC3 from LD-pruned markers.
# Install plink: conda install -c bioconda plink
# Input VCF: data/genotype.vcf.gz

set -euo pipefail

BASE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="${BASE}/data"
WORK_DIR="${BASE}/work"

VCF="${DATA_DIR}/genotype.vcf.gz"
IDS="${DATA_DIR}/phenotyped_ids.txt"

RAW="${WORK_DIR}/genotype_raw"
FILTERED="${WORK_DIR}/genotype_filtered"
KEEP2="${WORK_DIR}/keep2.txt"
PRUNE="${WORK_DIR}/prune"
PCA="${WORK_DIR}/pca"
Q_FILE="${WORK_DIR}/q_matrix.txt"

MAF_MIN=0.05
MISS_MAX=0.10
PCA_N=3
PRUNE_WINDOW=50
PRUNE_STEP=5
PRUNE_R2=0.2

mkdir -p "${WORK_DIR}"

if [[ ! -s "${VCF}" ]]; then
    echo "missing ${VCF}"
    exit 1
fi

echo "== 1  vcf to plink binary"
plink --vcf "${VCF}" \
      --double-id \
      --vcf-half-call m \
      --biallelic-only strict \
      --make-bed \
      --out "${RAW}"

if [[ -s "${IDS}" ]]; then
    awk '{print $1, $1}' "${IDS}" > "${KEEP2}"
else
    awk '{print $2, $2}' "${RAW}.fam" > "${KEEP2}"
fi

echo "== 2  maf and missing rate"
plink --bfile "${RAW}" \
      --keep "${KEEP2}" \
      --maf "${MAF_MIN}" \
      --geno "${MISS_MAX}" \
      --make-bed \
      --out "${FILTERED}"

echo "== 3  ld pruning for covariates"
plink --bfile "${FILTERED}" \
      --indep-pairwise "${PRUNE_WINDOW}" "${PRUNE_STEP}" "${PRUNE_R2}" \
      --out "${PRUNE}"

echo "== 4  q matrix"
plink --bfile "${FILTERED}" \
      --extract "${PRUNE}.prune.in" \
      --pca "${PCA_N}" header \
      --out "${PCA}"

awk 'NR > 1 {print $1, $2, $3, $4, $5}' "${PCA}.eigenvec" > "${Q_FILE}"

echo "== 5  emmax input"
plink --bfile "${FILTERED}" \
      --recode12 \
      --transpose \
      --out "${WORK_DIR}/emmax_in"

echo "maf threshold          : ${MAF_MIN}"
echo "missing rate threshold : ${MISS_MAX}"
echo "variants before filter : $(wc -l < "${RAW}.bim")"
echo "variants after filter  : $(wc -l < "${FILTERED}.bim")"
echo "samples                : $(wc -l < "${WORK_DIR}/emmax_in.tfam")"
echo "q matrix               : ${Q_FILE}"
echo "emmax input            : ${WORK_DIR}/emmax_in.tped/.tfam"
