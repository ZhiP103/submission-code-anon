# Algorithm S2. Association run

```
INPUT:  G (tped / tfam), Q, phenotype tables, association binary, kinship binary
OUTPUT: association statistics per trait, variance component estimates

1  estimate the kinship matrix from G when the matrix is absent
2  for each phenotype table
3      keep individuals present in both the phenotype table and G
4      fit the linear mixed model with the kinship matrix as random effect and Q as fixed covariates
5      write the association statistics of all SNPs
6      archive the variance component estimates
7  end for
8  return the association statistics
```
