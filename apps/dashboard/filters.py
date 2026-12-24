from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django import forms
from django.db.models import Q

from apps.branch.models import BranchModel

MOSCOW = ZoneInfo("Europe/Moscow")
DAY = timedelta(days=1)
PERIODS = (
    ("today", "Сегодня"),
    ("yesterday", "Вчера"),
    ("7d", "Последние 7 дней"),
    ("30d", "Последние 30 дней"),
    ("month", "Текущий месяц"),
    ("previous_month", "Предыдущий месяц"),
    ("year", "Текущий год"),
    ("custom", "Произвольный диапазон"),
)


@dataclass(frozen=True)
class DateRange:
    start: date
    end: date

    @property
    def days(self):
        return (self.end - self.start).days + 1

    @property
    def previous(self):
        return DateRange(self.start - timedelta(days=self.days), self.start - DAY)

    def lookups(self, field="created_at"):
        return {
            f"{field}__gte": datetime.combine(self.start, time.min, MOSCOW),
            f"{field}__lt": datetime.combine(self.end + DAY, time.min, MOSCOW),
        }

    def condition(self, field="created_at"):
        return Q(**self.lookups(field))


class DashboardFilters(forms.Form):
    period = forms.ChoiceField(choices=PERIODS, required=False, label="Период")
    start = forms.DateField(
        required=False, label="С даты", input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    end = forms.DateField(
        required=False, label="По дату", input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    branch = forms.ModelChoiceField(
        queryset=BranchModel.objects.order_by("name"), required=False,
        label="Филиал", empty_label="Все филиалы",
    )

    def __init__(self, data, *, today, branches):
        self.today = today
        data = data.copy()
        data.setdefault("period", "30d")
        if data.get("period") != "custom":
            data.pop("start", None)
            data.pop("end", None)
        super().__init__(data)
        self.fields["branch"].queryset = branches.order_by("name")

    def clean(self):
        cleaned = super().clean()
        period = cleaned.get("period")
        if period is None:
            return cleaned

        today = self.today
        month_start = today.replace(day=1)
        last_month_end = month_start - DAY
        if period == "custom":
            for field in ("start", "end"):
                if not cleaned.get(field) and field not in self.errors:
                    self.add_error(field, "Укажите дату.")
            if self.errors:
                return cleaned
            start, end = cleaned["start"], cleaned["end"]
            if start > end:
                self.add_error("end", "Дата окончания должна быть не раньше даты начала.")
                return cleaned
        else:
            start, end = {
                "today": (today, today),
                "yesterday": (today - DAY, today - DAY),
                "7d": (today - 6 * DAY, today),
                "30d": (today - 29 * DAY, today),
                "month": (month_start, today),
                "previous_month": (last_month_end.replace(day=1), last_month_end),
                "year": (today.replace(month=1, day=1), today),
            }[period or "30d"]

        selected = DateRange(start, end)
        if selected.start.toordinal() <= selected.days or end == date.max:
            raise forms.ValidationError("Диапазон выходит за пределы допустимых дат.")
        cleaned["dates"] = selected
        return cleaned
