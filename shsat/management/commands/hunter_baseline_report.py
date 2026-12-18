from django.core.management.base import BaseCommand
from django.utils import timezone

from shsat.models import TestAttempt, Answer


class Command(BaseCommand):
    help = "Show Hunter baseline completion details for outreach"

    def handle(self, *args, **options):
        attempts = (
            TestAttempt.objects.filter(
                is_completed=True,
                test__exam_type="hunter",
                test__is_free=True,
            )
            .select_related("parent__user", "test")
            .order_by("-submitted_at")
        )

        if not attempts.exists():
            self.stdout.write("No completed Hunter baselines found.")
            return

        for a in attempts:
            p = a.parent
            days = (timezone.now() - a.submitted_at).days
            answers = list(
                Answer.objects.filter(attempt=a)
                .select_related("question")
            )
            rc = [ans for ans in answers if ans.question.section == "reading_comprehension"]
            qr = [ans for ans in answers if ans.question.section == "quantitative_reasoning"]
            ma = [ans for ans in answers if ans.question.section == "math_achievement"]
            rc_correct = sum(1 for ans in rc if ans.is_correct)
            qr_correct = sum(1 for ans in qr if ans.is_correct)
            ma_correct = sum(1 for ans in ma if ans.is_correct)
            rc_pct = round(rc_correct / len(rc) * 100) if rc else 0
            qr_pct = round(qr_correct / len(qr) * 100) if qr else 0
            ma_pct = round(ma_correct / len(ma) * 100) if ma else 0
            total = len(rc) + len(qr) + len(ma)
            total_pct = round(a.composite_score / total * 100) if a.composite_score and total else 0

            # Top traps
            from shsat.forms import DISTRACTOR_CHOICES
            import re
            dist_labels = {}
            for entry in DISTRACTOR_CHOICES:
                if isinstance(entry[1], (list, tuple)) and entry[0] not in ("",):
                    for key, label in entry[1]:
                        dist_labels[key] = label
                elif entry[0]:
                    dist_labels[entry[0]] = entry[1]

            wrong = [ans for ans in answers if ans.selected_answer and not ans.is_correct]
            trap_counts = {}
            for ans in wrong:
                dt = ans.question.distractor_types or {}
                trap = dt.get(ans.selected_answer, "")
                if trap:
                    raw_label = dist_labels.get(trap, trap.replace("_", " ").title())
                    clean_label = re.sub(r"^\([EM]\)\s*", "", raw_label)
                    trap_counts[clean_label] = trap_counts.get(clean_label, 0) + 1
            top_traps = sorted(trap_counts.items(), key=lambda x: x[1], reverse=True)[:3]

            # Weakest section
            sections = {"Reading": rc_pct, "Quantitative Reasoning": qr_pct, "Math Achievement": ma_pct}
            weakest = min(sections, key=sections.get)
            strongest = max(sections, key=sections.get)

            self.stdout.write(f"\n{'='*60}")
            self.stdout.write(f"Parent: {p.user.email}")
            self.stdout.write(f"Child: {p.child_nickname or '(no nickname)'}")
            self.stdout.write(f"Test: {a.test.title}")
            self.stdout.write(f"Submitted: {a.submitted_at.strftime('%b %d, %Y')} ({days} days ago)")
            self.stdout.write(f"")
            self.stdout.write(f"  Reading Comprehension:    {rc_correct}/{len(rc)} ({rc_pct}%)")
            self.stdout.write(f"  Quantitative Reasoning:   {qr_correct}/{len(qr)} ({qr_pct}%)")
            self.stdout.write(f"  Math Achievement:         {ma_correct}/{len(ma)} ({ma_pct}%)")
            self.stdout.write(f"  Overall:                  {a.composite_score}/{total} ({total_pct}%)")
            self.stdout.write(f"")
            self.stdout.write(f"  Strongest: {strongest} ({sections[strongest]}%)")
            self.stdout.write(f"  Weakest:   {weakest} ({sections[weakest]}%)")
            self.stdout.write(f"")
            self.stdout.write(f"  Top traps:")
            for label, count in top_traps:
                self.stdout.write(f"    - {label}: {count} questions")
            self.stdout.write(f"{'='*60}")
