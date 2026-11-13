// BYM2 (Riebler et al. 2016) Poisson model with interval-censored cells.
// Unit i (county or supervertex) has log rate  eta_i = b0 + sigma * ( sqrt(rho / s) * phi_i + sqrt(1 - rho) * theta_i ),
// phi ~ ICAR on the nerve graph (sum-to-zero), theta ~ N(0, 1), s = scaling factor making Var(phi_i) ~ 1 on average.
// A unit owns one or more cells (place-years) that share eta_i:
//   exact cell:     y_c ~ Poisson(n_c * exp(eta))
//   censored cell:  P(lo_c <= y_c <= hi_c | eta)   ("Data suppressed": 1..4)
// Cells that are not available carry no likelihood (they are simply absent from the data).
data {
  int<lower=1> N;                                   // units
  int<lower=1> E;                                   // edges
  array[E] int<lower=1, upper=N> node1;
  array[E] int<lower=1, upper=N> node2;
  real<lower=0> scaling_factor;
  int<lower=0> Cx;                                  // exact cells
  array[Cx] int<lower=1, upper=N> unit_x;
  array[Cx] int<lower=0> y_x;
  vector<lower=0>[Cx] log_n_x;
  int<lower=0> Cc;                                  // censored cells
  array[Cc] int<lower=1, upper=N> unit_c;
  array[Cc] int<lower=1> lo_c;
  array[Cc] int<lower=1> hi_c;
  vector<lower=0>[Cc] log_n_c;
}
parameters {
  real b0;
  real<lower=0> sigma;
  real<lower=0, upper=1> rho;
  vector[N] theta;
  vector[N] phi;
}
transformed parameters {
  vector[N] eta = b0 + sigma * (sqrt(rho / scaling_factor) * phi + sqrt(1 - rho) * theta);
}
model {
  target += -0.5 * dot_self(phi[node1] - phi[node2]);          // ICAR
  sum(phi) ~ normal(0, 0.001 * N);                             // soft sum-to-zero
  theta ~ std_normal();
  b0 ~ normal(-9, 3);                                          // log rate per person-year; exp(-9) ~ 12 per 100k
  sigma ~ normal(0, 1.5);
  rho ~ beta(0.5, 0.5);
  y_x ~ poisson_log(log_n_x + eta[unit_x]);
  for (c in 1:Cc) {
    // log P(lo <= y <= hi) as a log-sum of pmf terms: stable for any mu (a difference of CDFs underflows when mu is large)
    real log_mu = log_n_c[c] + eta[unit_c[c]];
    vector[hi_c[c] - lo_c[c] + 1] lp;
    for (k in lo_c[c]:hi_c[c]) lp[k - lo_c[c] + 1] = poisson_log_lpmf(k | log_mu);
    target += log_sum_exp(lp);
  }
}
generated quantities {
  vector[N] rate = exp(eta);                                   // theta_i in the notation of METHODS section 5
}
