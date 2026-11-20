"""
Verify IRT scoring engine produces correct, consistent results.
Run: .venv/bin/python manage.py verify_irt
"""
from django.core.management.base import BaseCommand

from shsat.scoring import (
    IRT_CONFIG,
    irt_estimate_theta,
    irt_route_module,
    irt_theta_to_scaled,
    irt_theta_to_percent,
)


class Command(BaseCommand):
    help = "Verify IRT scoring functions"

    def handle(self, *args, **options):
        passed = 0
        failed = 0

        def check(name, condition, detail=""):
            nonlocal passed, failed
            if condition:
                self.stdout.write(self.style.SUCCESS(f"  PASS  {name}"))
                passed += 1
            else:
                self.stdout.write(self.style.ERROR(f"  FAIL  {name} — {detail}"))
                failed += 1

        diff = IRT_CONFIG["difficulty_map"]

        # -----------------------------------------------------------------
        self.stdout.write("\n1. Boundary scores")
        # -----------------------------------------------------------------

        # All correct on medium difficulty → high theta → near max score
        all_correct = [(True, diff["medium"])] * 50
        theta_ac = irt_estimate_theta(all_correct)
        score_ac = irt_theta_to_scaled(theta_ac)
        check("All correct → high score", score_ac >= 600,
              f"got {score_ac}")

        # All wrong on medium difficulty → low theta → near min score
        all_wrong = [(False, diff["medium"])] * 50
        theta_aw = irt_estimate_theta(all_wrong)
        score_aw = irt_theta_to_scaled(theta_aw)
        check("All wrong → low score", score_aw <= 250,
              f"got {score_aw}")

        # -----------------------------------------------------------------
        self.stdout.write("\n2. Score bounds [200, 650]")
        # -----------------------------------------------------------------

        check("All correct within bounds", 200 <= score_ac <= 650,
              f"got {score_ac}")
        check("All wrong within bounds", 200 <= score_aw <= 650,
              f"got {score_aw}")

        # Extreme thetas
        check("Theta -4 within bounds",
              200 <= irt_theta_to_scaled(-4.0) <= 650,
              f"got {irt_theta_to_scaled(-4.0)}")
        check("Theta +4 within bounds",
              200 <= irt_theta_to_scaled(4.0) <= 650,
              f"got {irt_theta_to_scaled(4.0)}")

        # -----------------------------------------------------------------
        self.stdout.write("\n3. Difficulty sensitivity")
        # -----------------------------------------------------------------

        # Same 30/50 correct, but on hard vs easy items
        hard_mix = [(True, diff["hard"])] * 30 + [(False, diff["hard"])] * 20
        easy_mix = [(True, diff["easy"])] * 30 + [(False, diff["easy"])] * 20

        theta_hard = irt_estimate_theta(hard_mix)
        theta_easy = irt_estimate_theta(easy_mix)
        check("Hard items correct → higher theta than easy items correct",
              theta_hard > theta_easy,
              f"hard={theta_hard:.3f}, easy={theta_easy:.3f}")

        score_hard = irt_theta_to_scaled(theta_hard)
        score_easy = irt_theta_to_scaled(theta_easy)
        check("Hard items correct → higher scaled score",
              score_hard > score_easy,
              f"hard={score_hard}, easy={score_easy}")

        # -----------------------------------------------------------------
        self.stdout.write("\n4. Monotonicity")
        # -----------------------------------------------------------------

        prev_theta = -999
        prev_score = -999
        mono_theta_ok = True
        mono_score_ok = True
        for n_correct in range(0, 51, 5):
            resp = ([(True, diff["medium"])] * n_correct
                    + [(False, diff["medium"])] * (50 - n_correct))
            t = irt_estimate_theta(resp)
            s = irt_theta_to_scaled(t)
            if t < prev_theta - 1e-9:
                mono_theta_ok = False
            if s < prev_score:
                mono_score_ok = False
            prev_theta = t
            prev_score = s
        check("Theta monotonically increases with more correct", mono_theta_ok)
        check("Scaled score monotonically increases with more correct", mono_score_ok)

        # -----------------------------------------------------------------
        self.stdout.write("\n5. Routing threshold")
        # -----------------------------------------------------------------

        # Exactly at threshold: half correct medium items → theta ≈ 0
        half = [(True, diff["medium"])] * 10 + [(False, diff["medium"])] * 10
        mod_half, theta_half = irt_route_module(half)
        check("50% medium routing → theta near 0",
              abs(theta_half) < 0.3,
              f"theta={theta_half:.3f}")

        # Strong performance → hard module
        strong = [(True, diff["medium"])] * 18 + [(False, diff["medium"])] * 2
        mod_strong, theta_strong = irt_route_module(strong)
        check("90% correct routing → hard module",
              mod_strong == "hard",
              f"got {mod_strong}, theta={theta_strong:.3f}")

        # Weak performance → easy module
        weak = [(True, diff["medium"])] * 4 + [(False, diff["medium"])] * 16
        mod_weak, theta_weak = irt_route_module(weak)
        check("20% correct routing → easy module",
              mod_weak == "easy",
              f"got {mod_weak}, theta={theta_weak:.3f}")

        # -----------------------------------------------------------------
        self.stdout.write("\n6. Easy vs hard module doesn't auto-boost")
        # -----------------------------------------------------------------

        # Same ability (25/50 correct), easy items vs hard items
        easy_path = [(True, diff["easy"])] * 25 + [(False, diff["easy"])] * 25
        hard_path = [(True, diff["hard"])] * 25 + [(False, diff["hard"])] * 25

        theta_ep = irt_estimate_theta(easy_path)
        theta_hp = irt_estimate_theta(hard_path)
        # Getting 50% on hard items means higher ability than 50% on easy items
        check("50% hard > 50% easy (no free boost for easy path)",
              theta_hp > theta_ep,
              f"hard_theta={theta_hp:.3f}, easy_theta={theta_ep:.3f}")

        # -----------------------------------------------------------------
        self.stdout.write("\n7. Composite = sigmoid(avg thetas), not avg(sigmoid(thetas))")
        # -----------------------------------------------------------------

        theta_a = 2.0
        theta_b = -1.0
        composite = irt_theta_to_scaled((theta_a + theta_b) / 2)
        avg_scaled = round((irt_theta_to_scaled(theta_a) + irt_theta_to_scaled(theta_b)) / 2)
        check("Composite ≠ average of section scaled scores",
              composite != avg_scaled,
              f"composite={composite}, avg_scaled={avg_scaled}")
        # Also check composite is reasonable
        check("Composite is between section scores",
              min(irt_theta_to_scaled(theta_a), irt_theta_to_scaled(theta_b))
              <= composite <=
              max(irt_theta_to_scaled(theta_a), irt_theta_to_scaled(theta_b)),
              f"composite={composite}")

        # -----------------------------------------------------------------
        self.stdout.write("\n8. Empty responses")
        # -----------------------------------------------------------------

        theta_empty = irt_estimate_theta([])
        check("Empty responses → prior mean",
              theta_empty == IRT_CONFIG["prior_mean"],
              f"got {theta_empty}")

        # -----------------------------------------------------------------
        self.stdout.write("\n9. Hunter percent scoring (0–100)")
        # -----------------------------------------------------------------

        # All correct → near 100%
        all_correct_pct = irt_theta_to_percent(irt_estimate_theta(all_correct))
        check("All correct → high percent", all_correct_pct >= 90,
              f"got {all_correct_pct}%")

        # All wrong → near 0%
        all_wrong_pct = irt_theta_to_percent(irt_estimate_theta(all_wrong))
        check("All wrong → low percent", all_wrong_pct <= 10,
              f"got {all_wrong_pct}%")

        # Bounds
        check("Percent at theta -4 >= 0",
              irt_theta_to_percent(-4.0) >= 0,
              f"got {irt_theta_to_percent(-4.0)}%")
        check("Percent at theta +4 <= 100",
              irt_theta_to_percent(4.0) <= 100,
              f"got {irt_theta_to_percent(4.0)}%")

        # Difficulty rewarded: same 60% correct, hard vs easy items
        hunter_hard = [(True, diff["hard"])] * 30 + [(False, diff["hard"])] * 20
        hunter_easy = [(True, diff["easy"])] * 30 + [(False, diff["easy"])] * 20
        pct_hard = irt_theta_to_percent(irt_estimate_theta(hunter_hard))
        pct_easy = irt_theta_to_percent(irt_estimate_theta(hunter_easy))
        check("Hard items correct → higher percent than easy",
              pct_hard > pct_easy,
              f"hard={pct_hard}%, easy={pct_easy}%")

        # Percent and scaled use same theta → consistent ordering
        for t in [-2.0, 0.0, 1.0, 2.0]:
            pct = irt_theta_to_percent(t)
            check(f"Percent at theta={t} in [0, 100]",
                  0 <= pct <= 100,
                  f"got {pct}%")

        # -----------------------------------------------------------------
        # Summary
        # -----------------------------------------------------------------
        self.stdout.write("")
        total = passed + failed
        if failed == 0:
            self.stdout.write(self.style.SUCCESS(
                f"All {total} tests PASSED"))
        else:
            self.stdout.write(self.style.ERROR(
                f"{failed}/{total} tests FAILED"))
