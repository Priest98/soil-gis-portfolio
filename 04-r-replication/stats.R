# One-way ANOVA with assumption checks, and Fisher's LSD, in base R.

anova_row <- function(y, group, name) {
  group <- factor(group)
  fit <- aov(y ~ group)
  a <- summary(fit)[[1]]
  med_dev <- abs(y - ave(y, group, FUN = median))              # Levene's test, median-centred
  data.frame(property = name, df1 = a$Df[1], df2 = a$Df[2], F = a$`F value`[1], anova_p = a$`Pr(>F)`[1],
             levene_p = summary(aov(med_dev ~ group))[[1]]$`Pr(>F)`[1],
             shapiro_p = shapiro.test(residuals(fit))$p.value,
             welch_p = oneway.test(y ~ group)$p.value,
             kruskal_p = kruskal.test(y, group)$p.value)
}

# Pairwise t tests using the pooled ANOVA error. This is what SPSS reports as LSD.
lsd_pairs <- function(y, group) {
  group <- factor(group)
  fit <- aov(y ~ group)
  mse <- deviance(fit) / df.residual(fit)
  m <- tapply(y, group, mean); n <- tapply(y, group, length)
  ij <- t(combn(levels(group), 2))
  diff <- m[ij[, 1]] - m[ij[, 2]]
  se <- sqrt(mse * (1 / n[ij[, 1]] + 1 / n[ij[, 2]]))
  p <- 2 * pt(-abs(diff / se), df.residual(fit))
  data.frame(a = ij[, 1], b = ij[, 2], difference = as.numeric(diff), p_lsd = as.numeric(p),
             p_holm = p.adjust(p, "holm"), row.names = NULL)
}

# Compact letters: each letter is a maximal set of groups with no significant pair inside it.
lsd_letters <- function(y, group, alpha = 0.05) {
  p <- lsd_pairs(y, group)
  m <- sort(tapply(y, factor(group), mean), decreasing = TRUE)
  g <- names(m)
  ok <- matrix(TRUE, length(g), length(g), dimnames = list(g, g))
  for (i in which(p$p_lsd < alpha)) ok[p$a[i], p$b[i]] <- ok[p$b[i], p$a[i]] <- FALSE
  sets <- list()
  grow <- function(r, cand, done) {                            # Bron-Kerbosch
    if (!length(cand) && !length(done)) sets[[length(sets) + 1]] <<- r
    for (v in cand) {
      nb <- setdiff(g[ok[v, ]], v)
      grow(c(r, v), intersect(cand, nb), intersect(done, nb))
      cand <- setdiff(cand, v); done <- c(done, v)
    }
  }
  grow(character(), g, character())
  sets <- sets[order(sapply(sets, function(s) min(match(s, g))))]
  lab <- sapply(g, function(x) paste(letters[which(sapply(sets, function(s) x %in% s))], collapse = ""))
  data.frame(group = g, n = as.integer(table(group)[g]), mean = as.numeric(m), letters = unname(lab))
}
