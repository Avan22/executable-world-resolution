from __future__ import annotations

from dataclasses import dataclass
from math import erf, log, sqrt
from typing import Protocol

import numpy as np
from scipy.optimize import brentq, minimize

from ewr.contracts.market_data import OptionNormalizedQuote, SurfaceFitRecord
from ewr.contracts.world import ChartPoint, CompletedSurfaceNode, QuantileChartPoint, WorldNode
from ewr.registry.hash_utils import stable_sha256


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def _black_forward_price(forward: float, strike: float, vol: float, maturity: float, is_call: bool) -> float:
    intrinsic = max(forward - strike, 0.0) if is_call else max(strike - forward, 0.0)
    if maturity <= 0.0 or vol <= 1.0e-10 or forward <= 0.0 or strike <= 0.0:
        return intrinsic
    sigma_root_t = vol * sqrt(maturity)
    d1 = (log(forward / strike) + 0.5 * sigma_root_t * sigma_root_t) / sigma_root_t
    d2 = d1 - sigma_root_t
    call = forward * _norm_cdf(d1) - strike * _norm_cdf(d2)
    return call if is_call else call - forward + strike


def _implied_vol_from_price(
    price: float,
    forward: float,
    strike: float,
    maturity: float,
    is_call: bool,
) -> float | None:
    if maturity <= 0.0 or forward <= 0.0 or strike <= 0.0 or price <= 0.0:
        return None
    intrinsic = max(forward - strike, 0.0) if is_call else max(strike - forward, 0.0)
    admissible_price = max(price, intrinsic + 1.0e-10)
    max_price = forward if is_call else strike
    if admissible_price >= max_price:
        return None

    def objective(vol: float) -> float:
        return _black_forward_price(forward, strike, vol, maturity, is_call) - admissible_price

    try:
        return float(brentq(objective, 1.0e-6, 5.0, maxiter=200))
    except ValueError:
        return None


def _days_to_expiry(snapshot_ts: str, expiry: str) -> int:
    snapshot_date = snapshot_ts[:10]
    snap = np.datetime64(snapshot_date)
    expiry_date = np.datetime64(expiry)
    return int(max((expiry_date - snap).astype(int), 0))


def _ssvi_total_variance(theta: float, rho: float, phi: float, log_moneyness: np.ndarray) -> np.ndarray:
    inside = (phi * log_moneyness + rho) ** 2 + max(1.0 - rho * rho, 1.0e-12)
    return 0.5 * theta * (1.0 + rho * phi * log_moneyness + np.sqrt(inside))


@dataclass(frozen=True)
class _SurfaceObservation:
    expiry: str
    tenor_days: int
    maturity: float
    strike: float
    option_type: str
    forward: float
    log_moneyness: float
    implied_vol: float
    total_variance: float
    weight: float


class SurfaceWorldEngine(Protocol):
    def fit_surface(self, quotes: tuple[OptionNormalizedQuote, ...]) -> SurfaceFitRecord: ...

    def build_world_nodes(self, fit: SurfaceFitRecord) -> tuple[WorldNode, ...]: ...

    def complete_surface(self, node: WorldNode) -> CompletedSurfaceNode: ...


class DeterministicSurfaceWorldEngine:
    def __init__(
        self,
        chart_config: dict,
        historical_chart_points: tuple[ChartPoint, ...] | None = None,
    ) -> None:
        self.chart_config = chart_config
        self.historical_chart_points = historical_chart_points or ()
        self._latest_fit: SurfaceFitRecord | None = None
        self._tenor_targets = (14, 30, 60)
        self._log_moneyness_knots = (-0.15, -0.05, 0.0, 0.05, 0.15)

    def fit_surface(self, quotes: tuple[OptionNormalizedQuote, ...]) -> SurfaceFitRecord:
        if not quotes:
            raise ValueError("fit_surface requires at least one normalized quote")

        observations = self._build_observations(quotes)
        if not observations:
            fit = SurfaceFitRecord(
                snapshot_ts=quotes[0].snapshot_ts,
                underlying=quotes[0].underlying,
                chart_version=self.chart_config["chart_version"],
                surface_model=self.chart_config["surface_model"],
                fit_status="UNDER_RESOLVED",
                objective_value=float("inf"),
                parameter_blob={},
                arbitrage_checks={"positive_theta": False, "theta_monotone": False, "grid_positive": False},
                residual_summary={"observation_count": 0.0, "center_x": 0.0, "center_a": 0.0, "center_s": 0.0, "center_tau": 0.0},
            )
            self._latest_fit = fit
            return fit

        tenor_days, theta_values, rho_values, phi_values, rmse_values = self._fit_expiry_slices(observations)
        base_forward = float(np.median([observation.forward for observation in observations]))
        interp_theta = self._interpolate_parameter(tenor_days, theta_values, self._tenor_targets)
        interp_rho = self._interpolate_parameter(tenor_days, rho_values, self._tenor_targets)
        interp_phi = self._interpolate_parameter(tenor_days, phi_values, self._tenor_targets)

        theta_14, theta_30, theta_60 = interp_theta
        rho_14, rho_30, rho_60 = interp_rho
        phi_14, phi_30, phi_60 = interp_phi

        center_x = 0.0
        center_a = float(theta_30)
        center_tau = float(theta_60 - theta_30)
        center_s = float(self._skew_from_params(theta_30, rho_30, phi_30, 30.0 / 365.0))

        grid_positive = bool(
            np.all(
                _ssvi_total_variance(theta_30, rho_30, phi_30, np.asarray(self._log_moneyness_knots, dtype=float))
                > 0.0
            )
        )
        positive_theta = bool(all(theta > 0.0 for theta in interp_theta))
        theta_monotone = bool(theta_14 <= theta_30 <= theta_60)
        fit_status = "SUCCESS" if positive_theta and theta_monotone and grid_positive else "UNDER_RESOLVED"

        parameter_blob = {
            "base_forward": base_forward,
            "theta_14": float(theta_14),
            "theta_30": float(theta_30),
            "theta_60": float(theta_60),
            "rho_14": float(rho_14),
            "rho_30": float(rho_30),
            "rho_60": float(rho_60),
            "phi_14": float(phi_14),
            "phi_30": float(phi_30),
            "phi_60": float(phi_60),
            "center_x": center_x,
            "center_a": center_a,
            "center_s": center_s,
            "center_tau": center_tau,
        }
        residual_summary = {
            "observation_count": float(len(observations)),
            "expiry_count": float(len(tenor_days)),
            "rmse_total_variance": float(np.mean(rmse_values)) if rmse_values else 0.0,
            "base_forward": base_forward,
            "center_x": center_x,
            "center_a": center_a,
            "center_s": center_s,
            "center_tau": center_tau,
        }
        fit = SurfaceFitRecord(
            snapshot_ts=quotes[0].snapshot_ts,
            underlying=quotes[0].underlying,
            chart_version=self.chart_config["chart_version"],
            surface_model=self.chart_config["surface_model"],
            fit_status=fit_status,
            objective_value=float(np.mean(rmse_values)) if rmse_values else 0.0,
            parameter_blob=parameter_blob,
            arbitrage_checks={
                "positive_theta": positive_theta,
                "theta_monotone": theta_monotone,
                "grid_positive": grid_positive,
                "rho_bounds": bool(all(abs(r) < 0.999 for r in interp_rho)),
                "phi_positive": bool(all(p > 0.0 for p in interp_phi)),
            },
            residual_summary=residual_summary,
        )
        self._latest_fit = fit
        return fit

    def build_world_nodes(self, fit: SurfaceFitRecord) -> tuple[WorldNode, ...]:
        center = ChartPoint(
            x=float(fit.residual_summary["center_x"]),
            a=float(fit.residual_summary["center_a"]),
            s=float(fit.residual_summary["center_s"]),
            tau=float(fit.residual_summary["center_tau"]),
        )
        history = self.historical_chart_points or self._synthetic_history(center)
        center_quantile = self._to_quantile_chart(center, history)

        nodes: list[WorldNode] = [
            self._world_node(
                layer="local",
                chart_point=center,
                quantile_point=center_quantile,
                construction_method="atlas_center",
                metadata={"radius": "0.0", "axis": "center"},
                parent_snapshot_ts=fit.snapshot_ts,
            )
        ]

        step_size = 0.10
        radial_levels = tuple(float(x) for x in self.chart_config["local_atlas"]["radial_levels"])
        axes = ("qx", "qa", "qs", "qtau")
        for axis in axes:
            for radius in radial_levels:
                for sign in (-1.0, 1.0):
                    delta = step_size * radius * sign
                    perturbed = QuantileChartPoint(
                        qx=np.clip(center_quantile.qx + (delta if axis == "qx" else 0.0), 0.005, 0.995),
                        qa=np.clip(center_quantile.qa + (delta if axis == "qa" else 0.0), 0.005, 0.995),
                        qs=np.clip(center_quantile.qs + (delta if axis == "qs" else 0.0), 0.005, 0.995),
                        qtau=np.clip(center_quantile.qtau + (delta if axis == "qtau" else 0.0), 0.005, 0.995),
                    )
                    chart_point = self._from_quantile_chart(perturbed, history)
                    nodes.append(
                        self._world_node(
                            layer="local",
                            chart_point=chart_point,
                            quantile_point=perturbed,
                            construction_method="sparse_symmetric_cross_polytope",
                            metadata={"radius": f"{radius:.4f}", "axis": axis, "sign": f"{sign:+.0f}"},
                            parent_snapshot_ts=fit.snapshot_ts,
                        )
                    )

        medoid_count = min(int(self.chart_config["historical_cloud"]["medoid_count"]), len(history))
        for point in self._select_medoid_points(history, medoid_count):
            quantile_point = self._to_quantile_chart(point, history)
            nodes.append(
                self._world_node(
                    layer="historical",
                    chart_point=point,
                    quantile_point=quantile_point,
                    construction_method="farthest_point_medoid",
                    metadata={},
                    parent_snapshot_ts=fit.snapshot_ts,
                )
            )

        return tuple(nodes)

    def complete_surface(self, node: WorldNode) -> CompletedSurfaceNode:
        if self._latest_fit is None:
            raise ValueError("complete_surface requires a prior fit_surface call")

        base = self._latest_fit.parameter_blob
        base_theta_14 = float(base.get("theta_14", 0.02))
        base_theta_30 = float(base.get("theta_30", 0.03))
        base_theta_60 = float(base.get("theta_60", 0.04))
        base_rho_14 = float(base.get("rho_14", -0.25))
        base_rho_30 = float(base.get("rho_30", -0.30))
        base_rho_60 = float(base.get("rho_60", -0.20))
        base_phi_14 = float(base.get("phi_14", 1.0))
        base_phi_30 = float(base.get("phi_30", 1.0))
        base_phi_60 = float(base.get("phi_60", 1.0))
        base_center = ChartPoint(
            x=float(base.get("center_x", 0.0)),
            a=float(base.get("center_a", base_theta_30)),
            s=float(base.get("center_s", 0.02)),
            tau=float(base.get("center_tau", base_theta_60 - base_theta_30)),
        )

        theta_30 = max(node.chart_point.a, 1.0e-6)
        theta_60 = max(theta_30 + node.chart_point.tau, theta_30 + 1.0e-6)
        theta_14 = max(min(theta_30 - 1.0e-6, base_theta_14 + (theta_30 - base_theta_30) - 0.50 * (node.chart_point.tau - base_center.tau)), 1.0e-6)

        rho_30 = self._rho_for_target_skew(theta_30, base_phi_30, node.chart_point.s)
        rho_scale = rho_30 / base_rho_30 if abs(base_rho_30) > 1.0e-6 else 1.0
        rho_14 = float(np.clip(base_rho_14 * rho_scale, -0.95, 0.95))
        rho_60 = float(np.clip(base_rho_60 * rho_scale, -0.95, 0.95))

        phi_scale = sqrt(max(base_theta_30, 1.0e-6) / theta_30)
        phi_14 = max(base_phi_14 * phi_scale, 1.0e-4)
        phi_30 = max(base_phi_30 * phi_scale, 1.0e-4)
        phi_60 = max(base_phi_60 * phi_scale, 1.0e-4)

        tenors = {14: (theta_14, rho_14, phi_14), 30: (theta_30, rho_30, phi_30), 60: (theta_60, rho_60, phi_60)}
        base_skew_14 = abs(self._skew_from_params(base_theta_14, base_rho_14, base_phi_14, 14.0 / 365.0))
        base_skew_30 = max(abs(base_center.s), 1.0e-6)
        base_skew_60 = abs(self._skew_from_params(base_theta_60, base_rho_60, base_phi_60, 60.0 / 365.0))
        skew_targets = {
            14: max(node.chart_point.s * (base_skew_14 / base_skew_30), 1.0e-6),
            30: max(node.chart_point.s, 1.0e-6),
            60: max(node.chart_point.s * (base_skew_60 / base_skew_30), 1.0e-6),
        }
        payload: dict[str, float] = {
            "theta_14": theta_14,
            "theta_30": theta_30,
            "theta_60": theta_60,
            "rho_14": rho_14,
            "rho_30": rho_30,
            "rho_60": rho_60,
            "phi_14": phi_14,
            "phi_30": phi_30,
            "phi_60": phi_60,
            "chart_x": node.chart_point.x,
            "chart_a": node.chart_point.a,
            "chart_s": node.chart_point.s,
            "chart_tau": node.chart_point.tau,
        }

        grid = []
        for tenor_day, (theta, rho, phi) in tenors.items():
            maturity = tenor_day / 365.0
            atm_iv = sqrt(theta / maturity)
            wing_target_variance = ((atm_iv + skew_targets[tenor_day]) ** 2) * maturity
            wing_diff = max(wing_target_variance - theta, 1.0e-6)
            curvature = max(wing_diff / 0.02, theta * 0.05, 1.0e-6)
            linear = max((wing_diff - 0.01 * curvature) / 0.10, 0.0)
            k = np.asarray(self._log_moneyness_knots, dtype=float)
            w = theta - linear * k + curvature * k * k
            w = np.maximum(w, 1.0e-8)
            payload[f"linear_{tenor_day}"] = float(linear)
            payload[f"curvature_{tenor_day}"] = float(curvature)
            for log_m, total_variance in zip(self._log_moneyness_knots, w, strict=True):
                payload[f"w_{tenor_day}_{log_m:+.2f}"] = float(total_variance)
                grid.append((tenor_day, log_m, float(total_variance)))

        objective_value = float(self._completion_objective(grid, node.chart_point, base_center))
        residual_anchor_distance = float(
            sqrt(
                (node.chart_point.x - base_center.x) ** 2
                + (node.chart_point.a - base_center.a) ** 2
                + (node.chart_point.s - base_center.s) ** 2
                + (node.chart_point.tau - base_center.tau) ** 2
            )
        )

        total_variance_grid = np.asarray([g[2] for g in grid], dtype=float).reshape(3, len(self._log_moneyness_knots))
        second_diff_k = np.diff(total_variance_grid, n=2, axis=1)
        arbitrage_checks = {
            "positive_total_variance": bool(np.all(total_variance_grid > 0.0)),
            "theta_monotone": bool(theta_14 <= theta_30 <= theta_60),
            "convex_in_log_moneyness": bool(np.all(second_diff_k >= -1.0e-8)),
        }
        fit_status = "SUCCESS" if all(arbitrage_checks.values()) else "UNDER_RESOLVED"
        return CompletedSurfaceNode(
            node_id=node.node_id,
            completion_version=str(self.chart_config["completion"]["objective"]),
            fit_status=fit_status,
            objective_value=objective_value,
            residual_anchor_distance=residual_anchor_distance,
            arbitrage_checks=arbitrage_checks,
            surface_payload=payload,
        )

    def _build_observations(self, quotes: tuple[OptionNormalizedQuote, ...]) -> tuple[_SurfaceObservation, ...]:
        quotes = tuple(q for q in quotes if q.long_eligible and q.mid > 0.0 and not q.stale)
        forwards = self._estimate_forwards(quotes)
        observations: list[_SurfaceObservation] = []
        for quote in quotes:
            tenor_days = _days_to_expiry(quote.snapshot_ts, quote.expiry)
            if tenor_days < 5:
                continue
            maturity = tenor_days / 365.0
            forward = forwards.get(quote.expiry)
            if forward is None or forward <= 0.0:
                continue
            is_call = quote.option_type.upper() == "C"
            implied_vol = _implied_vol_from_price(quote.mid, forward, quote.strike, maturity, is_call)
            if implied_vol is None:
                continue
            log_moneyness = log(quote.strike / forward)
            total_variance = implied_vol * implied_vol * maturity
            weight = 1.0 / max(quote.width_pct_mid or 0.05, 0.01)
            observations.append(
                _SurfaceObservation(
                    expiry=quote.expiry,
                    tenor_days=tenor_days,
                    maturity=maturity,
                    strike=quote.strike,
                    option_type=quote.option_type,
                    forward=forward,
                    log_moneyness=log_moneyness,
                    implied_vol=implied_vol,
                    total_variance=total_variance,
                    weight=weight,
                )
            )
        return tuple(observations)

    def _estimate_forwards(self, quotes: tuple[OptionNormalizedQuote, ...]) -> dict[str, float]:
        by_expiry_and_strike: dict[tuple[str, float], dict[str, float]] = {}
        for quote in quotes:
            bucket = by_expiry_and_strike.setdefault((quote.expiry, quote.strike), {})
            bucket[quote.option_type.upper()] = quote.mid

        forwards: dict[str, list[float]] = {}
        for (expiry, strike), bucket in by_expiry_and_strike.items():
            if "C" in bucket and "P" in bucket:
                forwards.setdefault(expiry, []).append(strike + bucket["C"] - bucket["P"])

        result: dict[str, float] = {}
        for expiry, values in forwards.items():
            result[expiry] = float(np.median(values))

        for expiry in {quote.expiry for quote in quotes}:
            if expiry in result:
                continue
            near_atm = [quote.strike for quote in quotes if quote.expiry == expiry and quote.wing_bucket == "near_atm"]
            if near_atm:
                result[expiry] = float(np.median(near_atm))
        return result

    def _fit_expiry_slices(
        self,
        observations: tuple[_SurfaceObservation, ...],
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, list[float]]:
        by_expiry: dict[str, list[_SurfaceObservation]] = {}
        for observation in observations:
            by_expiry.setdefault(observation.expiry, []).append(observation)

        tenor_days: list[float] = []
        theta_values: list[float] = []
        rho_values: list[float] = []
        phi_values: list[float] = []
        rmse_values: list[float] = []

        for expiry, obs_group in sorted(by_expiry.items(), key=lambda item: item[1][0].tenor_days):
            obs_group = sorted(obs_group, key=lambda obs: obs.strike)
            tenor = obs_group[0].tenor_days
            log_m = np.asarray([obs.log_moneyness for obs in obs_group], dtype=float)
            total_variance = np.asarray([obs.total_variance for obs in obs_group], dtype=float)
            weights = np.asarray([obs.weight for obs in obs_group], dtype=float)
            near_atm = [obs.total_variance for obs in obs_group if abs(obs.log_moneyness) <= 0.02]
            theta_init = float(np.median(near_atm)) if near_atm else float(np.median(total_variance))

            def objective(params: np.ndarray) -> float:
                theta, rho, phi = params
                prediction = _ssvi_total_variance(theta, rho, phi, log_m)
                residuals = prediction - total_variance
                return float(np.average(residuals * residuals, weights=weights))

            result = minimize(
                objective,
                x0=np.asarray([max(theta_init, 1.0e-4), -0.25, 1.0], dtype=float),
                bounds=[(1.0e-6, 3.0), (-0.999, 0.999), (1.0e-4, 50.0)],
                method="L-BFGS-B",
            )
            theta, rho, phi = result.x if result.success else np.asarray([max(theta_init, 1.0e-4), -0.25, 1.0], dtype=float)
            rmse = sqrt(max(objective(np.asarray([theta, rho, phi], dtype=float)), 0.0))

            tenor_days.append(float(tenor))
            theta_values.append(float(theta))
            rho_values.append(float(rho))
            phi_values.append(float(phi))
            rmse_values.append(float(rmse))

        if not tenor_days:
            tenor_days = [14.0, 30.0, 60.0]
            theta_values = [0.02, 0.03, 0.04]
            rho_values = [-0.20, -0.25, -0.15]
            phi_values = [1.0, 1.0, 1.0]
            rmse_values = [0.0, 0.0, 0.0]

        return (
            np.asarray(tenor_days, dtype=float),
            np.asarray(theta_values, dtype=float),
            np.asarray(rho_values, dtype=float),
            np.asarray(phi_values, dtype=float),
            rmse_values,
        )

    @staticmethod
    def _interpolate_parameter(
        tenor_days: np.ndarray,
        values: np.ndarray,
        tenor_targets: tuple[int, ...],
    ) -> np.ndarray:
        if len(tenor_days) == 1:
            return np.repeat(values[0], len(tenor_targets))
        x = np.sqrt(tenor_days)
        xp = np.sqrt(np.asarray(tenor_targets, dtype=float))
        return np.interp(xp, x, values, left=values[0], right=values[-1])

    @staticmethod
    def _skew_from_params(theta: float, rho: float, phi: float, maturity: float) -> float:
        wing_variance = float(_ssvi_total_variance(theta, rho, phi, np.asarray([-0.10], dtype=float))[0])
        atm_iv = sqrt(theta / maturity)
        wing_iv = sqrt(max(wing_variance, 1.0e-12) / maturity)
        return wing_iv - atm_iv

    def _rho_for_target_skew(self, theta: float, phi: float, target_skew: float) -> float:
        maturity = 30.0 / 365.0

        def skew_error(rho: float) -> float:
            return self._skew_from_params(theta, rho, phi, maturity) - target_skew

        grid = np.linspace(-0.95, 0.95, 51)
        grid_errors = np.asarray([abs(skew_error(float(rho))) for rho in grid], dtype=float)
        best_grid_rho = float(grid[int(np.argmin(grid_errors))])

        lower, upper = -0.95, 0.95
        if skew_error(lower) == 0.0:
            return lower
        if skew_error(upper) == 0.0:
            return upper
        if skew_error(lower) * skew_error(upper) < 0.0:
            try:
                return float(brentq(skew_error, lower, upper, maxiter=200))
            except ValueError:
                return best_grid_rho
        return best_grid_rho

    def _to_quantile_chart(self, point: ChartPoint, history: tuple[ChartPoint, ...]) -> QuantileChartPoint:
        return QuantileChartPoint(
            qx=self._empirical_quantile(np.asarray([p.x for p in history], dtype=float), point.x),
            qa=self._empirical_quantile(np.asarray([p.a for p in history], dtype=float), point.a),
            qs=self._empirical_quantile(np.asarray([p.s for p in history], dtype=float), point.s),
            qtau=self._empirical_quantile(np.asarray([p.tau for p in history], dtype=float), point.tau),
        )

    def _from_quantile_chart(self, point: QuantileChartPoint, history: tuple[ChartPoint, ...]) -> ChartPoint:
        return ChartPoint(
            x=self._inverse_empirical_quantile(np.asarray([p.x for p in history], dtype=float), point.qx),
            a=self._inverse_empirical_quantile(np.asarray([p.a for p in history], dtype=float), point.qa),
            s=self._inverse_empirical_quantile(np.asarray([p.s for p in history], dtype=float), point.qs),
            tau=self._inverse_empirical_quantile(np.asarray([p.tau for p in history], dtype=float), point.qtau),
        )

    def _empirical_quantile(self, sample: np.ndarray, value: float) -> float:
        sorted_sample = np.sort(sample)
        rank = np.searchsorted(sorted_sample, value, side="right")
        q = (rank + 0.5) / (len(sorted_sample) + 1.0)
        clip = float(self.chart_config["quantile_normalization"]["clipping_quantile"])
        return float(np.clip(q, clip, 1.0 - clip))

    @staticmethod
    def _inverse_empirical_quantile(sample: np.ndarray, quantile: float) -> float:
        clipped = float(np.clip(quantile, 0.0, 1.0))
        return float(np.quantile(np.sort(sample), clipped, method="linear"))

    def _synthetic_history(self, center: ChartPoint) -> tuple[ChartPoint, ...]:
        offsets = np.linspace(-1.5, 1.5, 21)
        history = []
        for offset in offsets:
            history.append(
                ChartPoint(
                    x=center.x + 0.02 * float(offset),
                    a=max(center.a + 0.004 * float(offset), 1.0e-4),
                    s=max(center.s + 0.005 * float(offset), 1.0e-4),
                    tau=max(center.tau + 0.003 * float(offset), 1.0e-4),
                )
            )
        return tuple(history)

    @staticmethod
    def _select_medoid_points(history: tuple[ChartPoint, ...], count: int) -> tuple[ChartPoint, ...]:
        if count <= 0 or not history:
            return ()
        vectors = np.asarray([[point.x, point.a, point.s, point.tau] for point in history], dtype=float)
        center = np.median(vectors, axis=0)
        first_index = int(np.argmin(np.linalg.norm(vectors - center, axis=1)))
        chosen = [first_index]
        while len(chosen) < min(count, len(history)):
            distances = np.min(
                np.asarray(
                    [np.linalg.norm(vectors - vectors[index], axis=1) for index in chosen],
                    dtype=float,
                ),
                axis=0,
            )
            next_index = int(np.argmax(distances))
            if next_index in chosen:
                break
            chosen.append(next_index)
        return tuple(history[index] for index in chosen)

    def _world_node(
        self,
        layer: str,
        chart_point: ChartPoint,
        quantile_point: QuantileChartPoint,
        construction_method: str,
        metadata: dict[str, str],
        parent_snapshot_ts: str,
    ) -> WorldNode:
        node_payload = {
            "layer": layer,
            "chart_point": chart_point,
            "quantile_chart_point": quantile_point,
            "construction_method": construction_method,
            "parent_snapshot_ts": parent_snapshot_ts,
            "metadata": metadata,
        }
        return WorldNode(
            node_id=stable_sha256(node_payload),
            layer=layer,
            horizon_trading_days=int(self.chart_config["horizon_trading_days"]),
            chart_point=chart_point,
            quantile_chart_point=quantile_point,
            construction_method=construction_method,
            parent_snapshot_ts=parent_snapshot_ts,
            metadata=metadata,
        )

    @staticmethod
    def _completion_objective(
        grid: list[tuple[int, float, float]],
        node_chart: ChartPoint,
        base_chart: ChartPoint,
    ) -> float:
        tenors = sorted({tenor for tenor, _, _ in grid})
        log_moneyness = sorted({log_m for _, log_m, _ in grid})
        matrix = np.zeros((len(tenors), len(log_moneyness)), dtype=float)
        tenor_index = {tenor: idx for idx, tenor in enumerate(tenors)}
        k_index = {value: idx for idx, value in enumerate(log_moneyness)}
        for tenor, log_m, total_variance in grid:
            matrix[tenor_index[tenor], k_index[log_m]] = total_variance

        curvature_penalty = 0.0
        if matrix.shape[1] >= 3:
            curvature_penalty += float(np.sum(np.diff(matrix, n=2, axis=1) ** 2))
        if matrix.shape[0] >= 3:
            curvature_penalty += float(np.sum(np.diff(matrix, n=2, axis=0) ** 2))
        anchor_distance = (
            (node_chart.x - base_chart.x) ** 2
            + (node_chart.a - base_chart.a) ** 2
            + (node_chart.s - base_chart.s) ** 2
            + (node_chart.tau - base_chart.tau) ** 2
        )
        return curvature_penalty + 0.10 * float(anchor_distance)
