# Checks stats.R against R's own pooled pairwise t tests. Run: Rscript test_stats.R
source("stats.R")
set.seed(1); g <- rep(c("A", "B", "C", "D"), c(8, 12, 5, 9)); y <- rnorm(34, c(A = 1, B = 2, C = 2.2, D = 4)[g])
ref <- pairwise.t.test(y, g, p.adjust.method = "none", pool.sd = TRUE)$p.value
p <- lsd_pairs(y, g)
stopifnot(all.equal(p$p_lsd, mapply(function(a, b) ref[b, a], p$a, p$b, USE.NAMES = FALSE)))
L <- lsd_letters(y, g); k <- setNames(strsplit(L$letters, ""), L$group)
for (i in seq_len(nrow(p))) stopifnot((length(intersect(k[[p$a[i]]], k[[p$b[i]]])) == 0) == (p$p_lsd[i] < .05))
cat("stats.R: all checks passed\n")
