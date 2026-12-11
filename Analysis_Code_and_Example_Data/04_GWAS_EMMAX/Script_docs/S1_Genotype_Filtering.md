# Algorithm S1. Genotype filtering and Q matrix

```
INPUT:  VCF, MAF_min, MISS_max, PCA_N, pruning window / step / r2, optional sample list
OUTPUT: G (tped / tfam), Q (PC1 ... PC_N)

1  read the VCF, treat half calls as missing
2  keep biallelic SNPs only
3  set family ID and individual ID to the sample name
4  keep the samples in the given list when the list is provided, otherwise keep all samples
5  drop SNPs whose missing rate exceeds MISS_max
6  drop SNPs whose minor allele frequency is below MAF_min
7  prune markers by linkage disequilibrium using the window, step and r2 threshold
8  estimate principal components on the pruned markers and take the first PCA_N components
9  write Q as family ID, individual ID and the retained components
10 transpose the filtered genotype into tped / tfam, missing genotype coded as 0
11 return G and Q
```
