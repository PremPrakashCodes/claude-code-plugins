import os
import unittest
from unittest import mock

import _path  # noqa: F401
from hud import config as config_mod
from hud import data as data_mod
from hud import render as render_mod
from hud.colors import strip_ansi

FIXED_NOW = 1_700_000_000.0


def build_config(**override):
    return config_mod._deep_merge(config_mod.DEFAULTS, override)


def render(payload, config):
    theme = config_mod.resolve_theme(config)
    data = data_mod.parse(payload)
    return render_mod.render(data, config, theme)


def visible(payload, config):
    with mock.patch.object(render_mod.time, "time", return_value=FIXED_NOW):
        return strip_ansi(render(payload, config))


# A path that exists nowhere -> git segment is deterministically skipped,
# while the project segment still shows the basename "claude".
NON_REPO_CWD = "/Users/you/Projects/claude"


def screenshot_payload():
    return {
        "model": {"display_name": "Opus 4.8 (1M context)"},
        "workspace": {"current_dir": NON_REPO_CWD},
        "context_window": {
            "context_window_size": 1_000_000,
            "current_usage": {
                "input_tokens": 20_000,
                "cache_creation_input_tokens": 6_000,
                "cache_read_input_tokens": 60_000,
            },
        },
        "rate_limits": {
            "five_hour": {"used_percentage": 6, "resets_at": FIXED_NOW + 8220},
            "seven_day": {"used_percentage": 44, "resets_at": FIXED_NOW + 280800},
        },
    }


class TestRender(unittest.TestCase):
    def test_screenshot_parity(self):
        line = visible(screenshot_payload(), build_config())
        self.assertEqual(
            line,
            "[Opus 4.8] | claude | ctx ▰▱▱▱▱▱▱▱▱▱ 86k/1.0M | 5h: 6% (2h 17m) | 7d: 44% (3d 6h)",
        )

    def test_model_short_strips_parenthetical(self):
        line = visible(screenshot_payload(), build_config(segments=["model"]))
        self.assertEqual(line, "[Opus 4.8]")

    def test_model_full_keeps_display_name(self):
        cfg = build_config(segments=["model"], model={"format": "full"})
        self.assertEqual(visible(screenshot_payload(), cfg), "[Opus 4.8 (1M context)]")

    def test_model_without_brackets(self):
        cfg = build_config(segments=["model"], model={"brackets": False})
        self.assertEqual(visible(screenshot_payload(), cfg), "Opus 4.8")

    def test_weekly_relabel(self):
        cfg = build_config(segments=["usage"], usage={"labels": {"7d": "weekly"}})
        line = visible(screenshot_payload(), cfg)
        self.assertIn("weekly: 44%", line)
        self.assertNotIn("7d:", line)

    def test_context_percent_mode(self):
        cfg = build_config(segments=["context"], context={"value": "percent"})
        self.assertEqual(
            visible(screenshot_payload(), cfg),
            "ctx ▰▱▱▱▱▱▱▱▱▱ 9%",
        )

    def test_context_both_mode(self):
        cfg = build_config(segments=["context"], context={"value": "both"})
        self.assertEqual(
            visible(screenshot_payload(), cfg),
            "ctx ▰▱▱▱▱▱▱▱▱▱ 86k/1.0M 9%",
        )

    def test_context_no_bar(self):
        cfg = build_config(segments=["context"], context={"bar": False, "value": "tokens"})
        self.assertEqual(visible(screenshot_payload(), cfg), "ctx 86k/1.0M")

    def test_usage_remaining_mode(self):
        cfg = build_config(
            segments=["usage"], usage={"value": "remaining", "windows": ["5h"], "showReset": False}
        )
        self.assertEqual(visible(screenshot_payload(), cfg), "5h: 94%")

    def test_usage_pace(self):
        def line(used, left, window="5h", source="five_hour"):
            limits = {source: {"used_percentage": used, "resets_at": FIXED_NOW + left}}
            usage = {"showPace": True, "showReset": False, "windows": [window]}
            return visible({"rate_limits": limits}, build_config(segments=["usage"], usage=usage))

        half = 2.5 * 3600
        self.assertEqual(line(60, half), "5h: 60% →120%")
        self.assertEqual(line(45, half), "5h: 45% →90%")
        self.assertEqual(line(40, half), "5h: 40%")  # on track
        self.assertEqual(line(9, 4.9 * 3600), "5h: 9%")  # too early to tell
        self.assertEqual(line(60, -5), "5h: 60%")  # reset already passed
        self.assertEqual(line(60, 3.5 * 86400, "7d", "seven_day"), "7d: 60% →120%")
        self.assertEqual(line(60, half, "spend", "spend_limit"), "spend: 60%")  # unknown length

    def test_segment_order_respected(self):
        cfg = build_config(segments=["context", "model"], context={"value": "percent"})
        line = visible(screenshot_payload(), cfg)
        self.assertTrue(line.startswith("ctx "))
        self.assertTrue(line.endswith("[Opus 4.8]"))

    def test_git_skipped_for_non_repo(self):
        line = visible(screenshot_payload(), build_config())
        self.assertNotIn("git:(", line)

    def test_expanded_layout_one_segment_per_line(self):
        cfg = build_config(
            layout="expanded", segments=["model", "context"], context={"value": "percent"}
        )
        lines = visible(screenshot_payload(), cfg).split("\n")
        self.assertEqual(lines, ["[Opus 4.8]", "ctx ▰▱▱▱▱▱▱▱▱▱ 9%"])

    def test_cost_and_session_segments(self):
        payload = screenshot_payload()
        payload["cost"] = {
            "total_cost_usd": 0.42,
            "total_duration_ms": 8220 * 1000,
            "total_lines_added": 10,
            "total_lines_removed": 3,
        }
        cfg = build_config(
            segments=["cost", "session"], session={"showDuration": True, "showLines": True}
        )
        line = visible(payload, cfg)
        self.assertEqual(line, "$0.42 | 2h 17m | +10 -3")

    def test_custom_separator(self):
        cfg = build_config(
            segments=["model", "context"], separator=" · ", context={"value": "percent"}
        )
        self.assertIn(" · ", visible(screenshot_payload(), cfg))

    def test_empty_payload_does_not_crash(self):
        line = visible({}, build_config())
        self.assertIsInstance(line, str)
        self.assertIn("ctx", line)

    def test_truncate_drops_trailing_cells(self):
        import os

        cfg = build_config()
        old = os.environ.get("COLUMNS")
        os.environ["COLUMNS"] = "20"
        try:
            line = visible(screenshot_payload(), cfg)
        finally:
            if old is None:
                os.environ.pop("COLUMNS", None)
            else:
                os.environ["COLUMNS"] = old
        # first cell always kept; overall width within the limit
        self.assertTrue(line.startswith("[Opus 4.8]"))
        self.assertLessEqual(len(line), 20 - 4)

    def test_width_margin_is_kept_free(self):
        cfg = build_config(segments=["model", "project"])  # 19 columns wide
        for columns, expected in (("23", "[Opus 4.8] | claude"), ("22", "[Opus 4.8]")):
            with mock.patch.dict("os.environ", {"COLUMNS": columns}):
                self.assertEqual(visible(screenshot_payload(), cfg), expected)

    def test_percent_of_full_window(self):
        payload = screenshot_payload()
        payload["context_window"]["used_percentage"] = 50
        for base, expected in (("autocompact", "ctx 50%"), ("window", "ctx 9%")):
            cfg = build_config(
                segments=["context"],
                context={"bar": False, "value": "percent", "percentOf": base},
            )
            self.assertEqual(visible(payload, cfg), expected)

    def test_spend_limit(self):
        limit = {"used_percentage": 120, "resets_at": FIXED_NOW + 8220}
        payload = {"rate_limits": {"spend_limit": limit}}
        cfg = build_config(segments=["usage"], usage={"showSpendAmount": True})
        self.assertEqual(visible(payload, cfg), "spend: 120% (2h 17m)")
        limit.update(used_usd=600, limit_usd=500)
        self.assertEqual(visible(payload, cfg), "spend: 120% $600.00/$500.00 (2h 17m)")
        cfg["usage"]["value"] = "remaining"
        self.assertIn("spend: 0%", visible(payload, cfg))

    def test_cache_segment(self):
        cfg = build_config(segments=["cache"])
        cache = {"warm": True, "hit_ratio": 0.91, "expires_at": FIXED_NOW + 60}
        self.assertEqual(visible({"prompt_cache": cache}, cfg), "cache: 91%")
        cache["expires_at"] = FIXED_NOW - 1
        self.assertEqual(visible({"prompt_cache": cache}, cfg), "cache: 91% cold")
        cache["caching_observed"] = False
        self.assertEqual(visible({"prompt_cache": cache}, cfg), "")

    def test_pr_segment(self):
        cfg = build_config(segments=["pr"])
        pr = {"number": 12, "url": "https://example.com/12", "review_state": "changes_requested"}
        self.assertEqual(visible({"pr": pr}, cfg), "PR #12 changes requested")
        self.assertIn("\x1b]8;;https://example.com/12\x07", render({"pr": pr}, cfg))
        pr.update(kind="mr", url="javascript:x", review_state=None)
        self.assertEqual(visible({"pr": pr}, cfg), "MR !12")
        self.assertNotIn("\x1b]8", render({"pr": pr}, cfg))

    def test_info_segments(self):
        cfg = build_config(segments=["effort", "agent", "worktree", "vim", "name"])
        payload = {
            "effort": {"level": "xhigh"},
            "fast_mode": True,
            "agent": {"name": "rev"},
            "workspace": {"git_worktree": "feat"},
            "vim": {"mode": "NORMAL"},
            "session_name": "my session",
        }
        self.assertEqual(
            visible(payload, cfg), "xhigh fast | agent: rev | wt: feat | NORMAL | my session"
        )
        self.assertEqual(visible({}, cfg), "")

    def test_newline_splits_rows(self):
        cfg = build_config(
            segments=["model", "newline", "pr", "newline", "project", "context"],
            context={"bar": False},
        )
        # The pr row has no data, so it leaves no blank line behind.
        self.assertEqual(visible(screenshot_payload(), cfg), "[Opus 4.8]\nclaude | ctx 86k/1.0M")
        # Each row is fitted to the terminal on its own.
        with mock.patch.dict("os.environ", {"COLUMNS": "16"}):
            self.assertEqual(visible(screenshot_payload(), cfg), "[Opus 4.8]\nclaude")
        cfg["layout"] = "expanded"
        self.assertEqual(visible(screenshot_payload(), cfg), "[Opus 4.8]\nclaude\nctx 86k/1.0M")

    def test_row_gap(self):
        cfg = build_config(segments=["model", "newline", "project"], rowGap=1)
        rows = render(screenshot_payload(), cfg).split("\n")
        self.assertEqual([strip_ansi(r).strip() for r in rows], ["[Opus 4.8]", "", "claude"])
        self.assertTrue(rows[1].strip())  # survives blank-line trimming
        for bad in (-1, None, "2"):
            cfg["rowGap"] = bad
            self.assertEqual(visible(screenshot_payload(), cfg), "[Opus 4.8]\nclaude")

    def test_bottom_gap(self):
        for layout in ("compact", "expanded"):
            cfg = build_config(segments=["model", "newline", "project"], layout=layout)
            self.assertEqual(visible(screenshot_payload(), cfg), "[Opus 4.8]\nclaude")
            cfg["bottomGap"] = 1
            rows = visible(screenshot_payload(), cfg).split("\n")
            self.assertEqual([r.strip() for r in rows], ["[Opus 4.8]", "claude", ""])
            self.assertTrue(render(screenshot_payload(), cfg).split("\n")[-1].strip())

    def test_context_window_size_comes_from_payload(self):
        cfg = build_config(segments=["context"], context={"value": "both"})
        usage = {"input_tokens": 500_000}
        window = {"context_window_size": 5_000_000, "current_usage": usage}
        self.assertEqual(visible({"context_window": window}, cfg), "ctx ▰▱▱▱▱▱▱▱▱▱ 500k/5.0M 10%")
        # No size reported: no made-up limit, bar or percentage.
        window = {"current_usage": usage}
        self.assertEqual(visible({"context_window": window}, cfg), "ctx 500k")
        # ... but a percentage Claude Code reports is still used.
        window["used_percentage"] = 10
        self.assertEqual(visible({"context_window": window}, cfg), "ctx ▰▱▱▱▱▱▱▱▱▱ 500k 10%")

    def test_token_limit_matches_percentage(self):
        def shown(tokens, percent, size=1_000_000, base="autocompact"):
            window = {
                "context_window_size": size,
                "used_percentage": percent,
                "current_usage": {"input_tokens": tokens},
            }
            cfg = build_config(
                segments=["context"], context={"value": "both", "bar": False, "percentOf": base}
            )
            return visible({"context_window": window}, cfg)

        self.assertEqual(shown(184_000, 46), "ctx 184k/400k 46%")
        self.assertEqual(shown(155_000, 39), "ctx 155k/400k 39%")
        self.assertEqual(shown(184_000, 46, base="window"), "ctx 184k/1.0M 18%")
        self.assertEqual(shown(184_000, 18), "ctx 184k/1.0M 18%")  # auto-compact off
        self.assertEqual(shown(8_000, 2), "ctx 8k/1.0M 2%")  # too early to tell
        self.assertEqual(shown(0, 0), "ctx 0/1.0M 0%")
        # The inferred limit stays put as usage grows.
        for size in (200_000, 1_000_000):
            for percent in range(5, 100):
                limit = size * 4 // 10
                line = shown(limit * percent // 100, percent, size=size)
                self.assertIn(f"/{limit // 1000}k ", line)

    def test_unknown_segment_ignored(self):
        cfg = build_config(segments=["model", "bogus", "context"], context={"value": "percent"})
        line = visible(screenshot_payload(), cfg)
        self.assertEqual(line, "[Opus 4.8] | ctx ▰▱▱▱▱▱▱▱▱▱ 9%")


class TestWindows(unittest.TestCase):
    def test_width_is_unknown_without_o_nonblock(self):
        # Windows raises this for os.O_NONBLOCK, which is an argument of os.open.
        with mock.patch.dict(os.environ), mock.patch.object(
            render_mod.os, "open", side_effect=AttributeError
        ):
            os.environ.pop("COLUMNS", None)
            self.assertEqual(render_mod._columns(), 0)


if __name__ == "__main__":
    unittest.main()
