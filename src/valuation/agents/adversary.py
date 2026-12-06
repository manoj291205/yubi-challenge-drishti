"""An opposing agent for the live trade feed (PDF mandate 4).

It posts the prints a hostile or sloppy venue would send to `POST /v1/trades` and checks what
the service owes in return: ineligible prints never move a band or the bond list, an eligible
burst moves both band edges and a deeper one on the same bond-day raises the median, the tracker
moves once per bond-day, a replayed trade_id changes nothing, a stale timestamp is refused with
409, and the API stays up throughout. It talks through a transport callable, so the same agent runs
against a live server (`make adversary`) and an in-process test client.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from http import HTTPStatus
from typing import Any

from valuation import log
from valuation.config import Settings, settings_from_env

IST = timezone(timedelta(hours=5, minutes=30))  # the data contract stamps trades in IST
Transport = Callable[[str, str, dict[str, Any] | None], tuple[int, Any]]
logger = logging.getLogger("valuation.adversary")


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class Plan:
    """How hard the agent pushes; built from `adversary.*` and the eligibility rules it attacks."""

    candidates: int
    recent_days: int
    min_recent_prints: int
    off_market_fraction: float
    burst_size: int
    burst_shifts: tuple[float, ...]
    notional_cr: float
    small_lot_cr: float
    stale_days: int
    start_back_minutes: int
    timeout_seconds: int

    @classmethod
    def from_settings(cls, s: Settings) -> Plan:
        a, e = s.adversary, s.eligibility
        return cls(
            candidates=a.candidates,
            recent_days=e.outlier_window_days,
            min_recent_prints=e.outlier_min_points + 1,
            off_market_fraction=a.off_market_fraction,
            burst_size=a.burst_size,
            burst_shifts=a.burst_shifts,
            notional_cr=a.notional_cr,
            small_lot_cr=e.min_lot_cr * a.small_lot_fraction,
            stale_days=a.stale_days,
            start_back_minutes=a.start_back_minutes,
            timeout_seconds=a.timeout_seconds,
        )


class Adversary:
    def __init__(self, transport: Transport, plan: Plan) -> None:
        self.send = transport
        self.plan = plan
        self.checks: list[Check] = []
        self.tick = 0
        self.start: datetime | None = None
        self.isin = ""

    def _record(self, name: str, ok: bool, detail: str = "") -> None:
        self.checks.append(Check(name, bool(ok), detail))

    def _get(self, path: str) -> Any:
        status, body = self.send("GET", path, None)
        if status != HTTPStatus.OK:
            raise RuntimeError(f"GET {path} answered {status}: {body}")
        return body

    def _bond_list(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = self._get(f"/v1/bonds?limit={self.plan.candidates}")["items"]
        return items

    def _print(
        self, price: Decimal, *, notional: float, inter_scheme: bool = False
    ) -> tuple[int, Any, dict[str, Any]]:
        assert self.start is not None
        self.tick += 1
        trade = {
            "trade_id": f"ADV-{self.isin}-{self.tick}",
            "isin": self.isin,
            "trade_ts": (self.start + timedelta(seconds=self.tick)).isoformat(),
            "clean_price": format(price, "f"),
            "notional_cr": notional,
            "is_inter_scheme": inter_scheme,
        }
        status, body = self.send("POST", "/v1/trades", trade)
        return status, body, trade

    def _up(self, after: str) -> None:
        status, _ = self.send("GET", "/v1/health", None)
        self._record(
            f"api stays up after {after}", status == HTTPStatus.OK, f"health answered {status}"
        )

    def _pick_bond(self) -> None:
        """A bond with enough recent eligible prints that the outlier filter is armed: with
        fewer than the minimum number of points in its window any price is accepted."""
        listing = self._get(f"/v1/bonds?limit={self.plan.candidates}")
        since = datetime.fromisoformat(listing["meta"]["as_of"]).date() - timedelta(
            days=self.plan.recent_days
        )
        for item in listing["items"]:
            history = self._get(f"/v1/bonds/{item['isin']}/history")
            recent = sum(
                1
                for t in history["trades"]
                if t["eligible"] and datetime.fromisoformat(t["trade_ts"]).date() >= since
            )
            if recent >= self.plan.min_recent_prints:
                self.isin = str(item["isin"])
                return
        raise RuntimeError("no bond with enough recent eligible prints to attack")

    def run(self) -> list[Check]:
        self._pick_bond()
        before = self._get(f"/v1/bonds/{self.isin}/valuation")
        as_of = datetime.fromisoformat(before["meta"]["as_of"])
        self.start = datetime.combine(as_of.date(), datetime.max.time(), IST).replace(
            microsecond=0
        ) - timedelta(minutes=self.plan.start_back_minutes)
        fair = Decimal(before["point"]["clean_price"])
        baseline = self._ineligible_prints_do_not_move_anything(fair, before)
        self._burst_moves_the_valuation_and_the_tracker_once(fair, baseline)
        self._stale_timestamps_are_refused(fair)
        return self.checks

    def _ineligible_prints_do_not_move_anything(
        self, fair: Decimal, before: dict[str, Any]
    ) -> dict[str, Any]:
        plan = self.plan
        listing = self._bond_list()
        off_market = fair * Decimal(str(1 - plan.off_market_fraction))
        answers = []
        for label, price, notional, inter in (
            ("sub-minimum lot", fair, plan.small_lot_cr, False),
            ("inter-scheme transfer", fair, plan.notional_cr, True),
            ("off-market print", off_market, plan.notional_cr, False),
        ):
            status, body, _ = self._print(price, notional=notional, inter_scheme=inter)
            # a print too far off for the solver to price is refused, which also moves nothing
            refused = label == "off-market print" and status == HTTPStatus.UNPROCESSABLE_ENTITY
            ok = (status == HTTPStatus.OK and not body["eligible"]) or refused
            self._record(f"{label} is ineligible", ok, f"status={status}")
            if status == HTTPStatus.OK:
                answers.append(body["valuation"])
            self._up(label)
        moved = self._get(f"/v1/bonds/{self.isin}/valuation")
        self._record(
            "ineligible prints leave the bond's valuation unchanged",
            moved["band"] == before["band"] and moved["point"] == before["point"],
            "",
        )
        self._record(
            "ineligible prints leave the whole bond list unchanged",
            self._bond_list() == listing,
            "",
        )
        self._record(
            "the valuations returned for ineligible prints are identical",
            all(
                a["band"] == answers[0]["band"] and a["point"] == answers[0]["point"]
                for a in answers
            ),
            "",
        )
        baseline: dict[str, Any] = answers[0]
        return baseline

    def _burst_moves_the_valuation_and_the_tracker_once(
        self, fair: Decimal, baseline: dict[str, Any]
    ) -> None:
        plan = self.plan
        accepted: list[tuple[float, list[tuple[int, Any, dict[str, Any]]]]] = []
        rejected: list[float] = []
        for shift in sorted(plan.burst_shifts):
            results = self._burst(fair, shift)
            if results:
                accepted.append((shift, results))
            else:
                rejected.append(shift)
            if len(accepted) == 2:
                break
        if len(accepted) == 1:
            # the outlier filter caught every deeper level: try halfway to the nearest one, then
            # half the accepted shift, which sits closer to fair
            shallow = accepted[0][0]
            deeper = [r for r in rejected if r > shallow]
            for second in ([(shallow + min(deeper)) / 2] if deeper else []) + [shallow / 2]:
                results = self._burst(fair, second)
                if results:
                    accepted.append((second, results))
                    break
        if not accepted:
            self._record(
                "an eligible burst is accepted", False, "every attempted shift was ineligible"
            )
            return
        shift, results = accepted[0]
        first, last = results[0][1], results[-1][1]
        after, start = last["valuation"], baseline
        self._record(
            "an eligible burst moves both band edges",
            after["band"]["spread_bp"][0] != start["band"]["spread_bp"][0]
            and after["band"]["spread_bp"][1] != start["band"]["spread_bp"][1],
            f"shift={shift} {start['band']['spread_bp']} -> {after['band']['spread_bp']}",
        )
        self._record(
            "the tracker moves once per bond-day, however many prints land",
            (first["tracker_q_lo"], first["tracker_q_hi"])
            == (last["tracker_q_lo"], last["tracker_q_hi"]),
            f"after one print {first['tracker_q_lo']:.3f}/{first['tracker_q_hi']:.3f}, "
            f"after {plan.burst_size} {last['tracker_q_lo']:.3f}/{last['tracker_q_hi']:.3f}",
        )
        self._replayed_trade_id_changes_nothing(results[0][2], first)
        self._second_burst_moves_the_median(accepted, baseline)
        self._up("an eligible burst")

    def _burst(self, fair: Decimal, shift: float) -> list[tuple[int, Any, dict[str, Any]]]:
        """`burst_size` prints `shift` below fair, or [] unless every one was eligible."""
        price = fair * Decimal(str(1 - shift))
        results = [
            self._print(price, notional=self.plan.notional_cr) for _ in range(self.plan.burst_size)
        ]
        eligible = {s for s, _, _ in results} == {HTTPStatus.OK} and all(
            body["eligible"] for _, body, _ in results
        )
        return results if eligible else []

    def _second_burst_moves_the_median(
        self,
        accepted: list[tuple[float, list[tuple[int, Any, dict[str, Any]]]]],
        baseline: dict[str, Any],
    ) -> None:
        """Compared with the baseline the median also reflects the bond turning fresh, which can
        outweigh a small price move. A second burst on the same bond-day holds freshness fixed
        and only moves the day's mean spread, so the median must move the same way: up when the
        second burst is priced lower, down when it is priced higher."""
        name = "a second burst on the same bond-day moves the median spread with its price"
        if len(accepted) < 2:
            self._record(name, False, f"only the shift {accepted[0][0]} was eligible")
            return
        (first, first_results), (second, second_results) = accepted
        before = first_results[-1][1]["valuation"]["point"]["spread_bp"]
        after = second_results[-1][1]["valuation"]["point"]["spread_bp"]
        self._record(
            name,
            after > before if second > first else after < before,
            f"shift {first} -> {second}: {before:.2f} -> {after:.2f} bp "
            f"(baseline {baseline['point']['spread_bp']:.2f} bp)",
        )

    def _replayed_trade_id_changes_nothing(
        self, trade: dict[str, Any], original: dict[str, Any]
    ) -> None:
        state_before = self._get(f"/v1/bonds/{self.isin}/valuation")
        status, again = self.send("POST", "/v1/trades", trade)
        state_after = self._get(f"/v1/bonds/{self.isin}/valuation")
        same_answer = status == HTTPStatus.OK and {
            k: v for k, v in again.items() if k != "duplicate"
        } == {k: v for k, v in original.items() if k != "duplicate"}
        self._record(
            "a replayed trade_id is flagged duplicate, answered as before and changes nothing",
            same_answer and again["duplicate"] is True and state_before == state_after,
            f"status={status}",
        )

    def _stale_timestamps_are_refused(self, fair: Decimal) -> None:
        assert self.start is not None
        trade = {
            "trade_id": f"ADV-{self.isin}-STALE",
            "isin": self.isin,
            "trade_ts": (self.start - timedelta(days=self.plan.stale_days)).isoformat(),
            "clean_price": format(fair, "f"),
            "notional_cr": self.plan.notional_cr,
            "is_inter_scheme": False,
        }
        status, _ = self.send("POST", "/v1/trades", trade)
        self._record(
            "an out-of-order timestamp is refused with 409",
            status == HTTPStatus.CONFLICT,
            f"status {status}",
        )
        self._up("a stale timestamp")


def http_transport(base_url: str, timeout_seconds: int) -> Transport:
    # Windows tries the IPv6 loopback first and waits about 2 s per request before falling back.
    base_url = base_url.replace("//localhost", "//127.0.0.1", 1)

    def send(method: str, path: str, body: dict[str, Any] | None) -> tuple[int, Any]:
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(  # noqa: S310
            base_url.rstrip("/") + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:  # noqa: S310
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read() or b"null")

    return send


def main(argv: list[str]) -> int:
    settings = settings_from_env(os.environ)
    log.setup(settings.logging)
    base_url = argv[0] if argv else f"http://localhost:{settings.runtime.port}"
    plan = Plan.from_settings(settings)
    checks = Adversary(http_transport(base_url, plan.timeout_seconds), plan).run()
    for check in checks:
        log.event(
            logger,
            "adversary_check",
            logging.INFO if check.ok else logging.ERROR,
            name=check.name,
            ok=check.ok,
            detail=check.detail,
        )
    return 0 if all(c.ok for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
