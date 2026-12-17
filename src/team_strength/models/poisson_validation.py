"""Daily expanding-window evaluation with equal or decaying match weights."""

from hashlib import sha256
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from scipy.stats import skellam

from team_strength.data.preparation import forecast_games
from team_strength.models import npxg, poisson, poisson_fit
from team_strength.validation import calibration_table, daily_splits, score_predictions

LOW_SCORES = [(0, 0), (1, 0), (0, 1), (1, 1)]
REVIEW_SAMPLING = {"tune": 3000, "draws": 3000, "target_accept": 0.99}


def predict_day(samples, schedule, seed):
    """Integrate independent Poisson scores over paired posterior draws."""
    rng = np.random.default_rng(seed)
    mu, h = samples.mu.values, samples.h.values
    effects = {}
    for team in sorted(set(schedule.home_team_id) | set(schedule.away_team_id)):
        if team in samples.indexes["team"]:
            club = samples.sel(team=team)
            effects[team] = club.attack.values, club.defense.values
        else:
            # A debutant has no match history. Draw from each sampled league distribution.
            effects[team] = (
                rng.normal(scale=samples.sigma_attack.values),
                rng.normal(scale=samples.sigma_defense.values),
            )

    predictions = []
    for game in schedule.itertuples(index=False):
        ah, dh = effects[game.home_team_id]
        aa, da = effects[game.away_team_id]
        if "beta_att" in samples:
            betas = samples.beta_att.values, samples.beta_def.values
            ah, dh = poisson.adjusted_effects(ah, dh, *betas, game.home_xgf, game.home_xga)
            aa, da = poisson.adjusted_effects(aa, da, *betas, game.away_xgf, game.away_xga)
        venue = 0 if game.neutral_ground else h / 2
        shift = venue
        if "gamma" in samples and pd.notna(game.lineup_gap):
            shift = shift + samples.gamma.values * game.lineup_gap / 2
        home = np.exp(mu + shift + ah - da)
        away = np.exp(mu - shift + aa - dh)
        # Conditional goal difference is Skellam. No score cutoff or simulated winner.
        p_away = skellam.cdf(-1, home, away).mean()
        p_draw = skellam.pmf(0, home, away).mean()
        zero = np.exp(-home - away)
        predictions.append({
            "p_home": 1 - p_away - p_draw, "p_draw": p_draw, "p_away": p_away,
            "home_rate": home.mean(), "away_rate": away.mean(),
            "home_rating": (np.exp(mu + ah) - np.exp(mu - dh)).mean(),
            "away_rating": (np.exp(mu + aa) - np.exp(mu - da)).mean(),
            "p_00": zero.mean(), "p_10": (zero * home).mean(),
            "p_01": (zero * away).mean(), "p_11": (zero * home * away).mean(),
        })
    return pd.concat([schedule.reset_index(drop=True), pd.DataFrame(predictions)], axis=1)


def match_weights(dates, day, half_life):
    """Discount by calendar days, including the offseason. Leave the prior unchanged."""
    age = (pd.Timestamp(day).normalize() - dates.dt.normalize()).dt.days.to_numpy()
    if not np.isfinite(half_life) or half_life <= 0 or not (age > 0).all():
        raise ValueError("Expected a positive half-life and strictly earlier match dates.")
    return np.exp2(-age / half_life)


def fit_day(history, schedule, half_life=None, *, review=False):
    day = schedule.match_date.min().normalize()
    if history.match_date.max() >= day:
        raise ValueError("Training must end before the forecast date.")
    seed = int(day.strftime("%Y%m%d"))
    start = perf_counter()
    weights = None if half_life is None else match_weights(history.match_date, day, half_life)
    use_xg = "home_xgf" in schedule
    sampling = REVIEW_SAMPLING if review else (npxg.SAMPLING if use_xg else {})
    with poisson.build_model(history, weights=weights, use_xg=use_xg):
        fit = poisson_fit.sample_model(seed, progressbar=False, **sampling)
    run, diagnostics = poisson_fit.fit_diagnostics(fit, len(history), perf_counter() - start)
    samples = fit["posterior"].to_dataset().stack(sample=("chain", "draw"))
    forecasts = predict_day(samples, schedule, seed + 1)
    label = "poisson" if weights is None else f"poisson_{half_life}d"
    if use_xg:
        label = "poisson_npxg"
        coefficients = ["beta_att", "beta_def"]
        if "gamma" in samples:
            label = "poisson_lineup"
            coefficients.append("gamma")
            # Same posterior and debut draws, with the lineup difference set to zero.
            usual = predict_day(samples, schedule.assign(lineup_gap=0.0), seed + 1)
            for column in ["p_home", "p_draw", "p_away", "home_rate", "away_rate"]:
                forecasts[f"usual_{column}"] = usual[column]
    if sampling:
        run["tune"] = sampling["tune"]
        run["target_accept"] = sampling["target_accept"]
        for metric in ["r_hat", "ess_bulk", "ess_tail"]:
            valid = diagnostics.dropna(subset=[metric])
            if not valid.empty:
                values = valid[metric]
                worst = values.idxmax() if metric == "r_hat" else values.idxmin()
                run[f"{metric}_parameter"] = valid.at[worst, "parameter"]
    if use_xg:
        for name in coefficients:
            run[name] = samples[name].values.mean()
            run[f"{name}_p05"], run[f"{name}_p95"] = np.quantile(samples[name].values, [0.05, 0.95])
    return forecasts.assign(
        model=label,
        history_through=history.match_date.max(), history_matches=len(history),
        diag_weight_sum=len(history) if weights is None else weights.sum(),
        **run.drop(columns="matches").add_prefix("diag_").iloc[0].to_dict(),
    )


def walk_forward(sides, cache, half_life=None, *, use_xg=False, lineup_gap=None, season=2025,
                 review_dates=None):
    """Cache completed days only. Invalidate on changed inputs or model code."""
    if season not in (2025, 2026):
        raise ValueError("Expected 2025 development or 2026 evaluation.")
    if season == 2026 and half_life is not None:
        raise ValueError("The 2026 models use equal match weights.")
    sides = sides.loc[sides.season.between(2024, season)]
    games = forecast_games(sides)
    rows = sides.loc[sides.side.eq("home")].set_index("match_id", drop=False)
    version = sha256(str(half_life).encode())
    if review_dates is not None:
        review_dates = set(pd.to_datetime(review_dates))
        available = set(games.loc[games.season.eq(season), "match_date"])
        if not review_dates or not review_dates <= available:
            raise ValueError("Expected review dates from the evaluation season.")
        version.update(str(REVIEW_SAMPLING).encode())
    if lineup_gap is not None and not use_xg:
        raise ValueError("M5 requires historical npxG.")
    if use_xg:
        if half_life is not None:
            raise ValueError("M4 and M5 use equal match weights.")
        features = npxg.prematch_features(sides)
        if lineup_gap is not None:
            if not features.index.sort_values().equals(lineup_gap.index.sort_values()):
                raise ValueError("Expected a lineup gap entry per fixture, including missing gaps.")
            features["lineup_gap"] = lineup_gap
        rows = rows.join(features)
        version.update(Path(npxg.__file__).read_bytes())
    for source in [poisson.__file__, poisson_fit.__file__, __file__]:
        version.update(Path(source).read_bytes())
    batches = []
    for history, schedule in daily_splits(games, season):
        if review_dates is not None and schedule.match_date.iloc[0] not in review_dates:
            continue
        training = rows.loc[history.match_id].reset_index(drop=True)
        if use_xg:
            schedule = schedule.join(features, on="match_id")
        key = version.copy()
        key.update(pd.util.hash_pandas_object(training, index=False).values.tobytes())
        key.update(pd.util.hash_pandas_object(schedule, index=False).values.tobytes())
        day = schedule.match_date.min().date()
        path = cache / f"{day}-{key.hexdigest()[:16]}.parquet"
        if path.exists():
            batch = pd.read_parquet(path)
        else:
            print(f"{day} · {len(training)} prior matches · {len(schedule)} forecasts", flush=True)
            batch = fit_day(training, schedule, half_life, review=review_dates is not None)
            cache.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix(".tmp")
            batch.to_parquet(temp, index=False)
            temp.replace(path)
        batches.append(batch)

    forecasts = pd.concat(batches, ignore_index=True)
    actual = rows.loc[forecasts.match_id]
    forecasts["outcome"] = forecasts.match_id.map(games.set_index("match_id").outcome)
    forecasts["goals_for"] = actual.goals_for.to_numpy()
    forecasts["goals_against"] = actual.goals_against.to_numpy()
    stats = forecasts.filter(regex="^diag_").columns
    daily = forecasts[["match_date", "history_matches", *stats]].drop_duplicates()
    daily.columns = daily.columns.str.removeprefix("diag_")
    daily["review"] = (
        (daily.divergences > 0) | (daily.max_depth_hits > 0) | (daily.max_r_hat >= 1.01)
        | (daily.min_bulk_ess < 400) | (daily.min_tail_ess < 400) | (daily.missing_diagnostics > 0)
    )
    return score_predictions(forecasts.drop(columns=stats)), daily


def check_fixtures(scored, *benchmarks):
    keys = ["match_id", "outcome", "home_team_id", "away_team_id", "match_date",
            "history_through", "history_matches", "neutral_ground"]
    for benchmark in benchmarks:
        paired = scored[keys].merge(benchmark[keys], on=keys, validate="1:1")
        if len(paired) != len(scored) or len(paired) != len(benchmark):
            raise ValueError("Models must share fixtures, outcomes and history cutoffs.")


def validation_tables(scored, daily, baseline, elo, *, m2=None, m5=None):
    """Compare identical fixtures and check the 2024 low-score pattern prospectively."""
    models = {"M0": baseline, "M1": elo}
    models.update({"M2": scored} if m2 is None else {"M2": m2, "M4": scored})
    if m5 is not None:
        models["M5"] = m5
    check_fixtures(scored, *models.values())
    comparison = pd.DataFrame([
        {"model": name, "matches": len(frame), "log_loss": frame.log_loss.mean(),
         "brier": frame.brier.mean(), "expected_draws": frame.p_draw.sum(),
         "actual_draws": frame.outcome.eq("draw").sum()}
        for name, frame in models.items()
    ])
    calibration = pd.concat([
        calibration_table(frame).assign(model=name) for name, frame in models.items()
    ], ignore_index=True)
    low = pd.DataFrame([
        {"score": f"{i}–{j}", "expected": scored[f"p_{i}{j}"].sum(),
         "observed": ((scored.goals_for == i) & (scored.goals_against == j)).sum()}
        for i, j in LOW_SCORES
    ])
    margins = scored.assign(
        gap=scored.home_rating - scored.away_rating,
        predicted=scored.home_rate - scored.away_rate,
        observed=scored.goals_for - scored.goals_against,
    )
    groups = pd.qcut(margins.gap, 5, labels=False, duplicates="drop")
    spread = margins.groupby(["neutral_ground", groups.rename("quintile")]).agg(
        matches=("match_id", "size"), gap=("gap", "mean"),
        predicted=("predicted", "mean"), observed=("observed", "mean"),
    ).reset_index()
    paired = scored[["match_id", "match_date", "log_loss"]].merge(
        elo[["match_id", "log_loss"]], on="match_id", suffixes=("_model", "_elo")
    )
    paired["difference"] = paired.log_loss_model - paired.log_loss_elo
    trend = paired.groupby("match_date", as_index=False).difference.sum()
    trend["cumulative_difference"] = trend.difference.cumsum()
    tables = {"comparison": comparison, "calibration": calibration, "daily": daily,
              "low_scores": low, "margins": spread, "trend": trend}
    if m2 is not None:
        rows = []
        comparisons = [("M4", name) for name in ("M0", "M1", "M2")]
        if m5 is not None:
            comparisons.append(("M5", "M4"))
        for candidate, name in comparisons:
            frame = models[candidate]
            losses = models[name].set_index("match_id").log_loss
            delta = frame.log_loss - frame.match_id.map(losses)
            rows.append({"model": candidate, "benchmark": name, "change": delta.mean(),
                         "paired_se": paired_se(delta, frame.match_date)})
        tables["paired"] = pd.DataFrame(rows)
    return tables


def paired_se(change, dates):
    """Cluster paired loss differences by date, allowing unequal batch sizes."""
    residuals = (change - change.mean()).groupby(dates).sum()
    n = len(residuals)
    if n < 2:
        return np.nan
    return np.sqrt(residuals.pow(2).sum() * n / (n - 1)) / len(change)
