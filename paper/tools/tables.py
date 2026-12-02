"""Таблиці LaTeX і числові макроси записки, побудовані з файлів results/*.json.

Усі числа в тексті записки беруться з макросів ``generated/values.tex``, тому
текст і таблиці завжди відповідають останньому запуску експериментів.
"""

from __future__ import annotations

import math
import re
import statistics
import subprocess
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import groupby
from operator import itemgetter

from scipy import stats

from petri.distributions import Delay
from qnet import estimate, load_network
from study.common import MODELS, load
from study.conveyor import ConveyorParameters
from study.metrics import COSTS
from study.variance_tests import SIGNIFICANCE
from tools.conveyor_protocol import conveyor_protocol
from tools.style import GENERATED, ROOT

INSTRUMENTAL = {
    4: "чотирма",
    5: "п'ятьма",
    6: "шістьма",
    7: "сімома",
    8: "вісьмома",
    9: "дев'ятьма",
}
"""Числівники в орудному відмінку: «з шістьма роботами»."""
INSTRUMENTAL_PLACES = {
    0: "без місць",
    1: "одним місцем",
    2: "двома місцями",
    3: "трьома місцями",
}

POLICY_NAMES = {
    "circulate": "повторний обхід",
    "wait-at-last": "очікування біля останнього робота",
    "wait-at-first": "очікування біля першого робота",
}


def num(value: float, digits: int = 3) -> str:
    if math.isinf(value):
        return "$\\infty$"
    return f"{value:.{digits}f}".replace(".", ",").replace("-", "−")


def integer(value: float) -> str:
    """Ціле число; розряди чисел від 10 000 відокремлюються вузьким пробілом."""
    text = f"{round(value):d}"
    if len(text) <= 4:
        return text
    groups = []
    while text:
        groups.insert(0, text[-3:])
        text = text[:-3]
    return "\\,".join(groups)


def moment(value: float) -> str:
    """Момент часу або тривалість: ціле з розрядами або десятковий дріб."""
    if float(value).is_integer():
        return integer(value)
    return f"{value:g}".replace(".", ",")


def exit_moment(value: float) -> str:
    return "$\\infty$" if math.isinf(value) else moment(value)


def counted(count: int, one: str, few: str, many: str) -> str:
    """Число з іменником у потрібній формі: 21 прогін, 22 прогони, 25 прогонів."""
    if count % 100 in range(11, 15):
        word = many
    elif count % 10 == 1:
        word = one
    elif count % 10 in (2, 3, 4):
        word = few
    else:
        word = many
    return f"{count}~{word}"


def times(value: float) -> str:
    return counted(round(value), "раз", "рази", "разів")


def p_value(value: float) -> str:
    """Рівень значущості у вигляді $a \\cdot 10^{-k}$ для дуже малих значень."""
    if value >= 0.001 or value == 0:
        return num(value, 3)
    mantissa, exponent = f"{value:.0e}".split("e")
    if mantissa == "10":
        mantissa, exponent = "1", str(int(exponent) + 1)
    return f"${mantissa} \\cdot 10^{{{int(exponent)}}}$"


def arrows(text: str) -> str:
    return text.replace(" → ", "~$\\rightarrow$~")


def events_text(events: Sequence[str]) -> str:
    return arrows("; ".join(events))


SMALL = ">{\\fontsize{12}{14}\\selectfont}"
"""Шрифт 12 пт для клітинок широкої таблиці."""

QUANTITY_UNITS = {"продуктивність": "продуктивність, 1/од. часу"}

SHORT_PLACES = {"Вхід": "Вх.", "Пристрої": "Пр.", "Оброблено": "Обр.", "Вихід": "Вих."}


VARIABLES = {
    "arrival_mean": lambda mean: num(1 / mean, 1),
    "service_mean": lambda mean: num(1 / mean, 2),
    "robots": str,
    "places": str,
    "travel": lambda time: num(time, 1),
    "policy": {
        "circulate": "обхід",
        "wait-at-last": "останній",
        "wait-at-first": "перший",
    }.get,
}


def variable_cells(parameters: dict, base: dict) -> list[str]:
    """Значення вхідних змінних; відмінні від базового варіанта виділено."""
    cells = []
    for key, text in VARIABLES.items():
        value = text(parameters[key])
        cells.append(value if parameters[key] == base[key] else f"\\textbf{{{value}}}")
    return cells


def place_header(name: str) -> str:
    """Скорочена назва позиції для шапки таблиці: «D1.Вхід» → «вх. D1»."""
    owner, _, place = name.rpartition(".")
    return f"{SHORT_PLACES[place]} {owner}" if owner else SHORT_PLACES[name]


def pm(estimate: dict, digits: int = 3) -> str:
    return (
        f"{num(estimate['mean'], digits)}~$\\pm$~{num(estimate['half_width'], digits)}"
    )


def kpitable(
    spec: str,
    caption: str,
    label: str,
    header: Sequence[str],
    rows: Iterable[Sequence[str]],
) -> str:
    head = " & ".join(f"\\textbf{{{h}}}" for h in header)
    body = "\n".join(" & ".join(row) + " \\\\ \\hline" for row in rows)
    return (
        f"\\begin{{kpitable}}{{{spec}}}{{{caption}\\label{{{label}}}}}{{{head}}}\n"
        f"{body}\n\\end{{kpitable}}\n"
    )


def write(name: str, text: str) -> None:
    GENERATED.mkdir(parents=True, exist_ok=True)
    (GENERATED / f"{name}.tex").write_text(text)


class Values:
    """Збирає макроси \\newcommand з числами для тексту."""

    def __init__(self) -> None:
        self.lines: list[str] = []

    def add(self, name: str, value: str) -> None:
        if not re.fullmatch(r"[A-Za-z]+", name):
            raise ValueError(f"ім'я макросу лише з літер: {name}")
        value = value.replace(" -- ", "~-- ")
        self.lines.append(f"\\newcommand\\{name}{{{value}}}")

    def text(self) -> str:
        return (
            "% Згенеровано tools.tables, не редагувати вручну.\n"
            + "\n".join(self.lines)
            + "\n"
        )


# ---- верифікація -----------------------------------------------------------------


def network_parameters(name: str) -> str:
    """Вхідні змінні мережі з аналітичним розв'язком."""
    networks = (load_network(path) for path in sorted(MODELS.glob("verify_*.toml")))
    network = next(n for n in networks if n.name == name)
    parts = [f"інтервал надходження {delay_text(s.interval)}" for s in network.sources]
    for system in network.systems:
        channels = moment(system.channels)
        places = "$\\infty$" if math.isinf(system.capacity) else moment(system.capacity)
        parts.append(
            f"{system.name}~-- c~=~{channels}, max~=~{places}, "
            f"{delay_text(system.service)}"
        )
        parts += [
            f"{system.name}~$\\rightarrow$~{route.target.replace('out', 'вихід')} "
            f"{num(route.probability, 1)}"
            for route in system.routes
            if route.probability is not None
        ]
    return "; ".join(parts)


def delay_text(delay: Delay) -> str:
    text = re.sub(r"\d+\.\d+", lambda m: f"{float(m[0]):.3g}", str(delay))
    return text.replace(".", ",")


def verification(values: Values) -> None:
    data = load("verification")
    analytic = data["analytic"]
    rows = []
    for network, checks in groupby(analytic["rows"], key=itemgetter("network")):
        title = f"{network}: {network_parameters(network)}"
        rows.append((f"\\multicolumn{{4}}{{|L{{15.2cm}}|}}{{\\textit{{{title}}}}}",))
        rows += [
            (
                QUANTITY_UNITS.get(r["quantity"], r["quantity"]),
                num(r["theory"], 4),
                pm(r["simulation"], 4),
                "так" if r["inside_interval"] else "ні",
            )
            for r in checks
        ]
    write(
        "verification_analytic",
        kpitable(
            "|L{7.4cm}|c|c|c|",
            "Порівняння результатів імітації з аналітичними значеннями "
            f"({analytic['runs']} прогонів по {moment(analytic['until'])} од. часу)",
            "tab:verification-analytic",
            ["Характеристика", "Теорія", "Імітація", "В інтервалі"],
            rows,
        ),
    )
    values.add("VerTime", moment(analytic["until"]))
    values.add("VerWarmup", moment(analytic["warmup"]))
    values.add("VerRuns", str(analytic["runs"]))
    values.add("VerSummary", verification_summary(analytic["rows"], data["recheck"]))

    trace_places = list(data["trace"][0]["marking"])
    trace_exits = list(data["trace"][0]["exits"])
    trace_rows = [
        (
            moment(r["time"]),
            events_text(r["events"]),
            *(exit_moment(r["exits"][name]) for name in trace_exits),
            *(str(r["marking"][name]) for name in trace_places),
        )
        for r in data["trace"]
    ]
    write(
        "verification_trace",
        kpitable(
            "|c|L{4.6cm}|"
            + "C{0.8cm}|" * len(trace_exits)
            + "C{1.1cm}|" * len(trace_places),
            "Протокол подій прикладу з блокуванням маршруту (час -- в одиницях часу)",
            "tab:trace",
            [
                "t",
                "Подія",
                *(f"E\\textsubscript{{{name}}}" for name in trace_exits),
                *(place_header(name) for name in trace_places),
            ],
            trace_rows,
        ),
    )

    time_rows = [
        (
            moment(r["time"]),
            events_text(r["events"]),
            exit_moment(r["next_arrival"]),
            str(r["generated"]),
            str(r["blocked_attempts"]),
            str(r["exited"]),
        )
        for r in data["trace_time"]
    ]
    write(
        "verification_trace_time",
        kpitable(
            "|c|L{8.2cm}|c|c|c|c|",
            "Протокол подій прикладу з блокуванням джерела (час -- в одиницях часу)",
            "tab:trace-time",
            [
                "t",
                "Подія",
                "t\\textsubscript{0}",
                "N\\textsubscript{input}",
                "N\\textsubscript{blocked}",
                "N\\textsubscript{processed}",
            ],
            time_rows,
        ),
    )
    conveyor_trace = conveyor_protocol()
    robot_names = list(conveyor_trace[0]["robots"])
    protocol_rows = [
        (
            num(r["time"], 4),
            events_text(r["events"]),
            *(f"{state['K']} / {state['L']}" for state in r["robots"].values()),
            str(r["inside"]),
        )
        for r in conveyor_trace
    ]
    write(
        "conveyor_protocol",
        kpitable(
            "|c|L{6.4cm}|" + "c|" * len(robot_names) + "c|",
            "Фрагмент протоколу подій моделі ділянки",
            "tab:conveyor-protocol",
            ["t, хв", "Подія", *robot_names, "N(t), дет."],
            protocol_rows,
        ),
    )
    values.add("ProtocolStart", moment(round(conveyor_trace[0]["time"])))
    values.add("ProtocolEnd", moment(round(conveyor_trace[-1]["time"])))

    conveyor = data["conveyor"]
    base_parameters = conveyor["rows"][0]["parameters"]
    conv_rows = []
    for r in conveyor["rows"]:
        util = list(r["utilization"].values())
        conv_rows.append(
            (
                *variable_cells(r["parameters"], base_parameters),
                pm(r["productivity"]),
                pm(r["time_on_site"]),
                num(r["returns_per_part"]["mean"], 3),
                f"{num(util[0], 2)}…{num(util[-1], 2)}",
            )
        )
    write(
        "verification_conveyor",
        "{\\setlength{\\tabcolsep}{4pt}\n"
        + kpitable(
            "|"
            + "|".join(
                SMALL + column
                for column in (
                    "C{1.5cm}",
                    "C{1.5cm}",
                    "c",
                    "c",
                    "C{0.7cm}",
                    "c",
                    "C{2.5cm}",
                    "C{2.5cm}",
                    "c",
                    "c",
                )
            )
            + "|",
            "Результати імітації моделі ділянки за різних значень вхідних змінних "
            f"({conveyor['runs']} прогонів по {moment(conveyor['until'])} хв)",
            "tab:verification-conveyor",
            [
                "$\\lambda$, дет./хв",
                "$\\mu$, дет./хв",
                "n",
                "m",
                "$\\tau$, хв",
                "Правило",
                "P, дет./хв",
                "W, хв",
                "R",
                "$\\rho_1$…$\\rho_n$",
            ],
            conv_rows,
        )
        + "}\n",
    )
    values.add("ConvVerTime", moment(conveyor["until"]))
    values.add("ConvVerWarmup", moment(conveyor["warmup"]))
    values.add("ConvVerRuns", str(conveyor["runs"]))
    base = conveyor["rows"][0]
    values.add("BaseProductivity", num(base["productivity"]["mean"], 3))
    values.add("BaseTime", num(base["time_on_site"]["mean"], 3))
    util = list(base["utilization"].values())
    values.add("BaseUtilFirst", num(util[0], 3))
    values.add("BaseUtilLast", num(util[-1], 3))
    values.add("BaseUtilSum", num(sum(util), 3))
    by_label = {r["label"]: r for r in conveyor["rows"]}
    for key, label in (
        ("NoPlaces", "без місць очікування"),
        ("TwoPlaces", "два місця очікування"),
        ("SixRobots", "шість роботів"),
        ("SlowBelt", "повільніша стрічка"),
        ("WaitLast", "очікування біля останнього робота"),
        ("HighLoad", "більша інтенсивність надходження"),
    ):
        row = by_label[label]
        values.add(f"Ver{key}Time", num(row["time_on_site"]["mean"], 3))
        values.add(f"Ver{key}Returns", num(row["returns_per_part"]["mean"], 3))
    values.add(
        "VerWaitLastBlocked",
        num(by_label["очікування біля останнього робота"]["blocked_on_belt"], 2),
    )
    values.add("CalendarEvents", integer(data["calendars"]["events"]))
    values.add("CalendarTime", moment(data["calendars"]["until"]))


def values_word(count: int) -> str:
    """«теоретичне значення» в потрібній формі після числа."""
    if count % 100 in range(11, 15) or count % 10 not in (1, 2, 3, 4):
        return "теоретичних значень"
    return "теоретичне значення" if count % 10 == 1 else "теоретичні значення"


def verification_summary(rows: list[dict], recheck: dict) -> str:
    """Речення про те, скільки теоретичних значень потрапили в довірчі інтервали."""
    outside = [r for r in rows if not r["inside_interval"]]
    if not outside:
        return (
            f"Усі {len(rows)} {values_word(len(rows))} потрапляють у 95-відсоткові "
            "довірчі інтервали."
        )
    listed = "; ".join(
        f"«{r['quantity']}» -- теорія {num(r['theory'], 4)}, імітація "
        f"{pm(r['recheck']['simulation'], 4)}"
        for r in outside
    )
    text = (
        f"У довірчі інтервали потрапили {len(rows) - len(outside)} з {len(rows)} "
        f"теоретичних значень; за довірчої ймовірності 0,95 для {len(rows)} перевірок "
        f"у середньому очікується {num(0.05 * len(rows), 1)} виходу за межі інтервалу. "
        f"Для величин поза інтервалом імітацію повторено на більшій вибірці "
        f"({recheck['runs']} прогонів по {moment(recheck['until'])} од. часу): "
        f"{listed}."
    )
    if all(r["recheck"]["inside_interval"] for r in outside):
        text += (
            " Теоретичні значення потрапляють у нові, вужчі інтервали, тож "
            "систематичної похибки алгоритму не виявлено."
        )
    return text


def tests(values: Values) -> None:
    """Кількість автоматичних тестів програми."""
    output = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "--collect-only", "-q"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    match = re.search(r"(\d+) tests? collected", output)
    if match is None:
        raise RuntimeError("не вдалося визначити кількість тестів")
    values.add("TestCount", match.group(1))


# ---- експерименти ------------------------------------------------------------------


def conditions(values: Values) -> None:
    data = load("conditions")
    pilot, ens, rep, chosen = (
        data[k] for k in ("pilot", "ensemble", "replications", "chosen")
    )
    values.add("PilotRuns", str(pilot["runs"]))
    values.add("PilotHorizon", moment(pilot["horizon"]))
    values.add("PilotEpsilon", num(pilot["epsilon"], 3))
    values.add("PilotT", moment(pilot["T"]))
    values.add("EnsembleRuns", str(ens["runs"]))
    values.add("EnsembleShare", num(100 * ens["steady_share"], 0))
    values.add("EnsembleSteady", num(ens["steady"], 2))
    values.add("EnsembleReached", moment(ens["reached"]))
    labels = ("Plan", "Wide", "NoPlaces", "Last", "First")
    for label, variant in zip(labels, data["heavy"], strict=True):
        values.add(f"Heavy{label}Reached", moment(variant["reached"]))
    values.add("RepPilots", str(rep["pilot_runs"]))
    values.add("RepSigma", num(rep["sigma"], 4))
    values.add("RepEpsilon", num(rep["epsilon"], 2))
    values.add("RunUntil", moment(chosen["until"]))
    values.add("RunUntilPlain", f"{chosen['until']:g}")
    values.add("RunWarmupPlain", f"{chosen['warmup']:g}")
    values.add("RunWarmup", moment(chosen["warmup"]))
    values.add("RunObservation", moment(chosen["until"] - chosen["warmup"]))
    values.add(
        "RunsNominative",
        counted(chosen["runs"], "прогін", "прогони", "прогонів"),
    )
    values.add("Runs", str(chosen["runs"]))


def section(title: str) -> tuple[str]:
    """Рядок-підзаголовок на всю ширину таблиці з трьох стовпчиків."""
    return (f"\\multicolumn{{3}}{{|l|}}{{\\textit{{{title}}}}}",)


ANOVA_SUMS = {
    "S\\textsubscript{факт}": "s_factor",
    "S\\textsubscript{залиш}": "s_residual",
    "d\\textsubscript{факт}": "d_factor",
    "d\\textsubscript{залиш}": "d_residual",
}


def significant_digits(value: float) -> str:
    """Три значущі цифри; дуже малі числа записуються зі степенем десяти."""
    if value >= 0.001:
        return f"{value:.3g}".replace(".", ",")
    mantissa, exponent = f"{value:.1e}".split("e")
    mantissa = mantissa.replace(".", "{,}")
    return f"${mantissa} \\cdot 10^{{{int(exponent)}}}$"


def anova(values: Values) -> None:
    data = load("anova")
    results = [
        data["responses"][key]["overall"] for key in ("time_on_site", "productivity")
    ]
    rows: list[tuple[str, ...]] = [
        section("Середні значення: хв -- для W, дет./хв -- для P"),
        *(
            (POLICY_NAMES[level], *(num(o["means"][k], 3) for o in results))
            for k, level in enumerate(data["levels"])
        ),
        section("Суми квадратів і дисперсії: хв$^2$ -- для W, (дет./хв)$^2$ -- для P"),
        *(
            (label, *(significant_digits(o[key]) for o in results))
            for label, key in ANOVA_SUMS.items()
        ),
        section("Критерій Фішера"),
        ("F", *(num(o["f"], 1) for o in results)),
        ("вплив значущий", *("так" if o["significant"] else "ні" for o in results)),
    ]
    critical_f = num(results[0]["f_critical"], 2)
    write(
        "anova",
        kpitable(
            "|L{9cm}|C{2.8cm}|C{2.8cm}|",
            "Результати дисперсійного аналізу впливу правила руху деталі "
            f"(F\\textsubscript{{кр}}~=~{critical_f})",
            "tab:anova",
            ["Величина", "W", "P"],
            rows,
        ),
    )
    time = data["responses"]["time_on_site"]
    o = time["overall"]
    for level, mean in zip(data["levels"], o["means"], strict=True):
        name = {"circulate": "Circ", "wait-at-last": "Last", "wait-at-first": "First"}
        values.add(f"Anova{name[level]}Time", num(mean, 3))
    values.add("AnovaMaxDifference", num(max(o["means"]) - min(o["means"]), 2))
    values.add("AnovaTimeF", num(o["f"], 1))
    values.add("AnovaFcrit", num(o["f_critical"], 2))
    values.add("AnovaDfFactor", str(o["levels"] - 1))
    values.add("AnovaDfResidual", str(o["levels"] * (o["runs"] - 1)))
    prod = data["responses"]["productivity"]["overall"]
    values.add("AnovaProdF", num(prod["f"], 2))
    pair_rows = []
    pairs = time["pairs"]
    for key, c in pairs.items():
        a, b = key.split("|")
        pair_rows.append(
            (
                f"{POLICY_NAMES[a]} -- {POLICY_NAMES[b]}",
                num(c["difference"], 3),
                num(abs(c["t"]), 1),
                p_value(c["p_value"]),
                "так" if c["significant"] else "ні",
            )
        )
    write(
        "anova_pairs",
        kpitable(
            "|L{6.6cm}|c|c|c|c|",
            "Попарне порівняння рівнів фактора за часом перебування деталі",
            "tab:anova-pairs",
            ["Пара рівнів", "Різниця W, хв", "|t|", "p-значення", "Значуща"],
            pair_rows,
        ),
    )
    alpha = next(iter(pairs.values()))["alpha"]
    values.add("AnovaPairAlpha", num(alpha, 3))
    values.add("AnovaPairCount", str(len(pairs)))
    homogeneity, welch = time["homogeneity"], time["welch"]
    g, critical = (
        num(homogeneity[key], 3).replace(",", "{,}") for key in ("g", "critical")
    )
    if homogeneity["homogeneous"]:
        clause = (
            "за критерієм Кохрена (формула~\\eqref{eq:cochran}) ця різниця незначуща "
            f"(\\mbox{{$G = {g} < G_{{\\text{{кр}}}} = {critical}$}})"
        )
        if homogeneity["g"] > 0.9 * homogeneity["critical"]:
            clause += ", хоча G близьке до критичного значення"
    else:
        clause = (
            "за критерієм Кохрена (формула~\\eqref{eq:cochran}) дисперсії неоднорідні "
            f"(\\mbox{{$G = {g} > G_{{\\text{{кр}}}} = {critical}$}})"
        )
    values.add("AnovaHomogeneity", clause)
    groups = [time["observations"][level] for level in data["levels"]]
    deviations = [statistics.stdev(g) for g in groups]
    values.add("AnovaStdMin", num(min(deviations), 3))
    values.add("AnovaStdMax", num(max(deviations), 3))
    values.add("AnovaWelchF", num(welch["f"], 1))
    values.add("AnovaWelchP", p_value(welch["p_value"]))
    halves = [estimate(g).half_width for g in groups]
    values.add("AnovaHalfBase", num(halves[0], 3))
    values.add("AnovaHalfMax", num(max(halves[1:]), 3))
    prod = data["responses"]["productivity"]
    values.add("AnovaProdWelchF", num(prod["welch"]["f"], 2))
    values.add("AnovaProdWelchP", p_value(prod["welch"]["p_value"]))
    values.add(
        "AnovaProdWelchVerdict",
        "значущий" if prod["welch"]["significant"] else "незначущий",
    )


def refinement_sentence(refinements: Sequence[dict]) -> str:
    """Чому прогони найменш точного експерименту довелося продовжити."""
    if not refinements:
        return ""
    first, last = refinements[0], refinements[-1]
    if any(r["experiment"] != first["experiment"] for r in refinements):
        raise RuntimeError("продовжено кілька експериментів: уточніть текст розділу 4")
    initial = first["length"] / 2
    return (
        f"За першими результатами G~=~{num(first['cochran_g'], 4)} ще перевищувало "
        f"критичне значення, бо вибіркова дисперсія в експерименті "
        f"№~{first['experiment']} виявилася значно більшою, ніж в інших. Тому його "
        f"прогони продовжено з {integer(initial)} до {integer(last['length'])}~хв. "
        "Оскільки тривалість змінено за результатом самої перевірки, повторний "
        "критерій підтверджує однорідність дисперсій, але не є строгим тестом. "
    )


def regression(values: Values) -> None:
    wide = load("regression_wide")
    wa = wide["analysis"]
    for f, label in zip(wide["factors"], ("One", "Two", "Three"), strict=True):
        digits = 0 if f["symbol"] == "X2" else 1
        values.add(f"WideX{label}Low", num(f["low"], digits))
        values.add(f"WideX{label}High", num(f["high"], digits))
    values.add("WideCochranG", num(wa["cochran_g"], 4))
    values.add("WideCochranCrit", num(wa["cochran_critical"], 4))
    values.add("WideVarianceRatio", times(max(wa["variances"]) / min(wa["variances"])))
    values.add("WideTimeMax", num(max(wa["means"]), 2))
    values.add("WideTimeMin", num(min(wa["means"]), 2))

    data = load("regression")
    a = data["analysis"]
    factors = data["factors"]
    plan_rows = []
    for j, (levels, mean, variance, length) in enumerate(
        zip(
            data["levels"],
            a["means"],
            a["variances"],
            data["observation_lengths"],
            strict=True,
        ),
        start=1,
    ):
        natural = [
            num(f["high"] if x > 0 else f["low"], 1 if f["symbol"] != "X2" else 0)
            for f, x in zip(factors, levels, strict=True)
        ]
        signs = ["$+$" if x > 0 else "$-$" for x in levels]
        plan_rows.append(
            (
                str(j),
                *signs,
                *natural,
                integer(length),
                num(mean, 4),
                num(1000 * variance, 3),
            )
        )
    write(
        "regression_plan",
        kpitable(
            "|c|c|c|c|c|c|c|c|c|c|",
            "Матриця планування $2^3$ і результати експериментів",
            "tab:regression-plan",
            [
                "№",
                "x\\textsubscript{1}",
                "x\\textsubscript{2}",
                "x\\textsubscript{3}",
                "X\\textsubscript{1}, дет./хв",
                "X\\textsubscript{2}",
                "X\\textsubscript{3}, хв",
                "T\\textsubscript{j}, хв",
                "$\\bar{y}_j$, хв",
                "D\\textsubscript{j}$\\cdot 10^3$, хв$^2$",
            ],
            plan_rows,
        ),
    )
    lengths = data["observation_lengths"]
    values.add("RegPilotRuns", str(data["pilot_runs"]))
    values.add("RegLengthMin", integer(min(lengths)))
    values.add("RegLengthMax", integer(max(lengths)))

    names = [
        "b\\textsubscript{0}",
        "b\\textsubscript{1}",
        "b\\textsubscript{2}",
        "b\\textsubscript{3}",
        "b\\textsubscript{12}",
        "b\\textsubscript{13}",
        "b\\textsubscript{23}",
        "b\\textsubscript{123}",
    ]
    coef_rows = [
        (name, num(b, 4), num(t, 2), "так" if s else "ні")
        for name, b, t, s in zip(
            names, a["coefficients"], a["student_t"], a["significant"], strict=True
        )
    ]
    write(
        "regression_coefficients",
        kpitable(
            "|c|c|c|c|",
            "Коефіцієнти рівняння регресії та їхня значущість",
            "tab:regression-coefficients",
            ["Коефіцієнт", "Значення, хв", "t\\textsubscript{k}", "Значущий"],
            coef_rows,
        ),
    )
    values.add("RegCorrelation", num(correlation_index(data), 4))
    for label, (point, observed) in zip(
        ("One", "Two"), control_points(data, load("optimization")), strict=True
    ):
        predicted = predict(a, point)
        values.add(f"RegCheck{label}Places", str(round(observed["places"])))
        values.add(f"RegCheck{label}Predicted", num(predicted, 3))
        values.add(f"RegCheck{label}Observed", num(observed["mean"], 3))
        values.add(f"RegCheck{label}Half", num(observed["half_width"], 3))
        error = 100 * (predicted - observed["mean"]) / observed["mean"]
        values.add(f"RegCheck{label}Error", num(error, 1))
    if not a["reproducible"]:
        raise RuntimeError("основний план невідтворюваний: текст розділу 4 хибний")
    values.add("RegRefinement", refinement_sentence(data["refinements"]))
    values.add("RegCochranG", num(a["cochran_g"], 4))
    values.add("RegCochranCrit", num(a["cochran_critical"], 4))
    values.add("RegReproducibility", num(1000 * a["reproducibility"], 3))
    values.add("RegStudentCrit", num(a["student_critical"], 3))
    values.add("RegSignificantCount", str(sum(a["significant"])))
    values.add(
        "RegEquationNormalized",
        equation(a["coefficients"], a["significant"], ["x_1", "x_2", "x_3"]),
    )
    values.add("RegEquationNatural", natural_equation(data["natural"]))
    labels = (
        "Zero",
        "One",
        "Two",
        "Three",
        "OneTwo",
        "OneThree",
        "TwoThree",
        "OneTwoThree",
    )
    for label, b in zip(labels, a["coefficients"], strict=True):
        values.add(f"RegB{label}", num(b, 3))
    values.add("RegBOneDouble", num(2 * a["coefficients"][1], 3))
    values.add("RegBThreeDouble", num(2 * a["coefficients"][3], 3))
    for f, label in zip(factors, ("One", "Two", "Three"), strict=True):
        digits = 0 if f["symbol"] == "X2" else 1
        values.add(f"RegX{label}Low", num(f["low"], digits))
        values.add(f"RegX{label}High", num(f["high"], digits))
        values.add(f"RegX{label}Center", num(f["center"], 1))
        values.add(f"RegX{label}Half", num(f["half_range"], 1))


def equation(
    coefficients: Sequence[float], significant: Sequence[bool], names: Sequence[str]
) -> str:
    terms = [(), (0,), (1,), (2,), (0, 1), (0, 2), (1, 2), (0, 1, 2)]
    parts = []
    for b, keep, term in zip(coefficients, significant, terms, strict=True):
        if not keep:
            continue
        monomial = "".join(names[i] for i in term)
        parts.append((b, monomial))
    return polynomial(parts)


def natural_equation(natural: dict[str, float]) -> str:
    names = ["X_1", "X_2", "X_3"]
    order = ["const", "0", "1", "2", "0+1", "0+2", "1+2", "0+1+2"]
    parts = []
    for key in order:
        if key in natural and abs(natural[key]) > 1e-9:
            monomial = (
                "" if key == "const" else "".join(names[int(i)] for i in key.split("+"))
            )
            parts.append((natural[key], monomial))
    return polynomial(parts)


def polynomial(parts: Sequence[tuple[float, str]], digits: int = 3) -> str:
    """Многочлен у два рядки; знак у місці розриву повторюється, як вимагає посібник."""
    middle = (len(parts) + 1) // 2
    text = ""
    for k, (b, monomial) in enumerate(parts):
        sign = " - " if b < 0 else " + "
        if k == middle:
            text += sign.rstrip() + " \\\\ "
        if k:
            text += sign
        elif b < 0:
            text += "-"
        text += num(abs(b), digits).replace(",", "{,}")
        if monomial:
            text += " " + monomial
    return text


def predict(analysis: dict, point: Sequence[float]) -> float:
    """Значення рівняння регресії (значущі доданки) в нормованій точці ``point``."""
    return sum(
        b * math.prod(point[i] for i in term)
        for b, term, significant in zip(
            analysis["coefficients"],
            analysis["terms"],
            analysis["significant"],
            strict=True,
        )
        if significant
    )


def correlation_index(data: dict) -> float:
    """Індекс кореляції за всіма спостереженнями плану.

    R = √(1 − Σ(y − ŷ)² / Σ(y − ȳ)²), де ŷ — значення рівняння регресії в точці
    плану, ȳ — середнє всіх спостережень.
    """
    a = data["analysis"]
    observations = data["observations"]
    grand = statistics.fmean(y for row in observations for y in row)
    residual = total = 0.0
    for levels, row in zip(data["levels"], observations, strict=True):
        predicted = predict(a, levels)
        residual += sum((y - predicted) ** 2 for y in row)
        total += sum((y - grand) ** 2 for y in row)
    return math.sqrt(1 - residual / total)


def control_points(regression: dict, optimization: dict) -> list[tuple[list, dict]]:
    """Точки перевірки рівняння регресії: базова ділянка з m = 1 і m = 2.

    Значення відгуку в цих точках отримано окремими прогонами в експерименті з
    пошуку мінімальних витрат (n = 5, λ = 4, τ = 0,5).
    """
    base = ConveyorParameters()
    factors = regression["factors"]
    centers = [(f["low"] + f["high"]) / 2 for f in factors]
    halves = [(f["high"] - f["low"]) / 2 for f in factors]
    points = []
    for v in optimization["variants"]:
        if v["robots"] != 5 or v["places"] not in (1, 2):
            continue
        natural = [1 / base.arrival_mean, float(v["places"]), base.travel]
        normalized = [
            (x - c) / h for x, c, h in zip(natural, centers, halves, strict=True)
        ]
        observed = v["time_on_site"] | {"places": v["places"]}
        points.append((normalized, observed))
    return sorted(points, key=lambda point: point[1]["places"])


@dataclass(frozen=True)
class CostDifference:
    """Різниця витрат двох варіантів за критерієм Велча."""

    mean: float
    half_width: float
    p_value: float


def cost_difference(
    first: dict, second: dict, part_cost: float, runs: int
) -> CostDifference:
    """Витрати залежать від випадкової величини лише через кількість деталей."""
    difference = first["cost"] - second["cost"]
    squares = [
        (part_cost * v["parts_on_site"]["std"]) ** 2 / runs for v in (first, second)
    ]
    error = math.sqrt(sum(squares))
    df = sum(squares) ** 2 / sum(square**2 / (runs - 1) for square in squares)
    return CostDifference(
        difference,
        float(stats.t.ppf(1 - SIGNIFICANCE / 2, df)) * error,
        2 * float(stats.t.sf(abs(difference) / error, df)),
    )


def cost_comparison(difference: CostDifference, saving: float, variants: int) -> str:
    text = (
        f"Різниця {num(difference.mean, 1)}~$\\pm$~{num(difference.half_width, 1)}~"
        f"у.о./год (критерій Велча, p-значення {p_value(difference.p_value)}) "
    )
    if difference.p_value >= SIGNIFICANCE:
        return text + "незначуща, тому за витратами ці варіанти не розрізнити."
    return (
        text + f"статистично значуща, але становить лише {num(saving, 1)}~\\% витрат. "
        f"Найдешевший з {variants} варіантів вибрано саме за найменшим значенням у "
        "випадкових прогонах, тому така мала перевага нічого не доводить; за витратами "
        "він і базовий практично рівноцінні."
    )


def optimization(values: Values) -> None:
    data = load("optimization")
    robots = [v["robots"] for v in data["variants"]]
    rows = []
    for v in data["variants"]:
        if not v["feasible"]:
            continue
        rows.append(
            (
                str(v["robots"]),
                str(v["places"]),
                pm(v["parts_on_site"], 2),
                pm(v["time_on_site"], 3),
                f"{num(v['cost'], 1)} $\\pm$ {num(v['cost_half_width'], 1)}",
            )
        )
    write(
        "optimization",
        kpitable(
            "|c|c|c|c|c|",
            "Результати перебору варіантів кількості роботів і місць очікування",
            "tab:optimization",
            ["n", "m", "$\\bar{N}$, дет.", "W, хв", "C, у.о./год"],
            rows,
        ),
    )
    best = data["best"]
    costs = data["costs"]
    values.add("OptRobotCost", num(costs["robot"], 0))
    values.add("OptPlaceCost", num(costs["place"], 0))
    values.add("OptPartCost", num(costs["part"], 0))
    values.add("OptBestRobotsWords", INSTRUMENTAL[best["robots"]])
    values.add("OptBestPlacesWords", INSTRUMENTAL_PLACES[best["places"]])
    values.add("OptBestRobotsCount", str(best["robots"]))
    values.add("OptBestPlacesCount", str(best["places"]))
    values.add("OptBestCost", num(best["cost"], 1))
    values.add("OptBestTime", num(best["time_on_site"]["mean"], 3))
    values.add("OptBestCostHalf", num(best["cost_half_width"], 1))
    base = next(v for v in data["variants"] if v["robots"] == 5 and v["places"] == 1)
    values.add("OptBaseCost", num(base["cost"], 1))
    values.add("OptBaseTime", num(base["time_on_site"]["mean"], 3))
    values.add("OptBaseCostHalf", num(base["cost_half_width"], 1))
    by_key = {(v["robots"], v["places"]): v for v in data["variants"] if v["feasible"]}
    values.add("OptFiveZeroCost", num(by_key[5, 0]["cost"], 1))
    values.add("OptFiveTwoTime", num(by_key[5, 2]["time_on_site"]["mean"], 3))
    values.add("OptSixTwoTime", num(by_key[6, 2]["time_on_site"]["mean"], 3))
    runs = data["conditions"]["runs"]
    difference = cost_difference(base, best, costs["part"], runs)
    saving = 100 * (base["cost"] - best["cost"]) / base["cost"]
    values.add("OptCostComparison", cost_comparison(difference, saving, len(by_key)))
    # Вартість робота, за якої базовий варіант і найдешевший варіант з іншою
    # кількістю роботів коштують однаково:
    # n·c_r + c_m·n·m + c_d·N = n_0·c_r + c_m·n_0·m_0 + c_d·N_0.
    other = min(
        (
            v
            for v in data["variants"]
            if v["feasible"] and v["robots"] != base["robots"]
        ),
        key=lambda v: v["cost"],
    )
    fixed = costs["place"] * (
        other["robots"] * other["places"] - base["robots"] * base["places"]
    ) + costs["part"] * (other["parts_on_site"]["mean"] - base["parts_on_site"]["mean"])
    extra_robots = other["robots"] - base["robots"]
    values.add("OptBreakEvenRobotCost", num(-fixed / extra_robots, 1))
    other_difference = cost_difference(base, other, costs["part"], runs)
    values.add(
        "OptBreakEvenHalf", num(other_difference.half_width / abs(extra_robots), 1)
    )
    values.add("OptSaving", num(saving, 1))
    values.add("OptFiveZeroHalf", num(by_key[5, 0]["time_on_site"]["half_width"], 3))
    # Нижня межа витрат: кожна деталь перебуває на ділянці щонайменше час обробки,
    # тож за формулою Літтла N ≥ λ/μ і C ≥ c_r·n + c_d·λ/μ.
    bound = costs["robot"] * max(robots) + costs["part"] * data["offered_load"]
    if bound <= best["cost"]:
        raise RuntimeError("межа перебору n не обґрунтована: збільште ROBOTS")
    values.add("OptLowerBound", num(bound, 0))
    values.add("OptOfferedLoad", num(data["offered_load"], 0))
    places = [v["places"] for v in data["variants"]]
    values.add("OptRobotsMin", str(min(robots)))
    values.add(
        "OptRobotsFirstFeasible",
        str(min(v["robots"] for v in data["variants"] if v["feasible"])),
    )
    values.add("OptRobotsMax", str(max(robots)))
    values.add("OptPlacesMin", str(min(places)))
    values.add("OptPlacesMax", str(max(places)))
    feasible = [v for v in data["variants"] if v["feasible"]]
    values.add("OptVariants", str(len(feasible)))


def performance(values: Values) -> None:
    data = load("performance")
    rows = []
    for heap, scan in zip(
        *(([r for r in data["rows"] if r["calendar"] == c]) for c in ("heap", "scan")),
        strict=True,
    ):
        rows.append(
            (
                str(heap["robots"]),
                integer(heap["events"]),
                num(heap["mean_pending"], 0),
                num(heap["seconds"], 2),
                num(heap["microseconds_per_event"], 2),
                num(scan["seconds"], 2),
                num(scan["microseconds_per_event"], 2),
            )
        )
    write(
        "performance",
        kpitable(
            "|C{0.9cm}|C{2.2cm}|C{2.2cm}|C{1.5cm}|C{2.3cm}|C{2.3cm}|C{2.4cm}|",
            "Час імітації з двома реалізаціями календаря подій "
            "(усього і в середньому на одну подію)",
            "tab:performance",
            [
                "n",
                "Кількість подій",
                "Кількість подій у календарі",
                "Купа, с",
                "Купа, мкс/подію",
                "Перегляд, с",
                "Перегляд, мкс/подію",
            ],
            rows,
        ),
    )
    heap = [r for r in data["rows"] if r["calendar"] == "heap"]
    scan = [r for r in data["rows"] if r["calendar"] == "scan"]
    values.add("PerfLoad", num(data["load"], 1))
    values.add("PerfArrivals", integer(data["arrivals"]))
    values.add("PerfHeapSmall", num(heap[0]["microseconds_per_event"], 1))
    values.add("PerfHeapLarge", num(heap[-1]["microseconds_per_event"], 1))
    values.add("PerfScanSmall", num(scan[0]["microseconds_per_event"], 1))
    values.add("PerfScanLarge", num(scan[-1]["microseconds_per_event"], 1))
    values.add("PerfSpeedup", times(scan[-1]["seconds"] / heap[-1]["seconds"]))
    values.add("PerfLargestRobots", str(heap[-1]["robots"]))
    values.add("PerfPendingLarge", num(heap[-1]["mean_pending"], 0))
    values.add("PerfPendingSmall", num(heap[0]["mean_pending"], 0))
    identical = all(r["identical"] for r in data["rows"])
    values.add("PerfIdentical", "однакові" if identical else "різні")


PROPOSAL_NAMES = ("базовий варіант", "шостий робот", "$\\tau$~=~0,4~хв", "обидві зміни")


def cost_change_sentence(saving: float) -> str:
    """Речення про зміну витрат через шостого робота; ``saving`` — у відсотках."""
    if abs(saving) < 1:
        return (
            "Витрати водночас майже не змінюються "
            f"(різниця {num(abs(saving), 1)}~\\%): вартість робота компенсується "
            "тим, що на ділянці менше незавершеного виробництва."
        )
    verb = "зменшуються" if saving > 0 else "зростають"
    return f"Витрати водночас {verb} на {num(abs(saving), 1)}~\\%."


def cost_estimate(variant: dict) -> str:
    """Витрати випадкові лише через кількість деталей на ділянці."""
    half_width = COSTS.part * variant["parts_on_site"]["half_width"]
    return f"{num(variant['cost'], 1)} $\\pm$ {num(half_width, 1)}"


def proposals(values: Values) -> None:
    data = load("proposals")
    rows = []
    for name, v in zip(PROPOSAL_NAMES, data["variants"].values(), strict=True):
        diff = v["time_difference"]
        rows.append(
            (
                name,
                pm(v["time_on_site"], 3),
                "--" if diff["mean"] == 0 else pm(diff, 3),
                num(v["productivity"]["mean"], 3),
                num(v["returns_per_part"]["mean"], 3),
                num(max(v["utilization"]), 3),
                cost_estimate(v),
            )
        )
    write(
        "proposals",
        kpitable(
            "|L{2.4cm}|c|c|C{1.5cm}|c|c|C{2.6cm}|",
            "Результати імітації запропонованих змін",
            "tab:proposals",
            [
                "Варіант",
                "W, хв",
                "Зміна W, хв",
                "P, дет./хв",
                "R",
                "$\\rho_{\\max}$",
                "C, у.о./год",
            ],
            rows,
        ),
    )
    variants = list(data["variants"].values())
    base = variants[0]["time_on_site"]["mean"]
    base_cost = variants[0]["cost"]
    accuracy = max(
        variants[0][key]["half_width"] / variants[0][key]["mean"]
        for key in ("productivity", "returns_per_part", "parts_on_site")
    )
    values.add("PropBaseAccuracy", num(100 * accuracy, 1))
    for v, label in zip(variants, ("Base", "Robot", "Belt", "Both"), strict=True):
        values.add(f"Prop{label}Time", num(v["time_on_site"]["mean"], 3))
        values.add(f"Prop{label}Cost", num(v["cost"], 1))
        values.add(f"Prop{label}Returns", num(v["returns_per_part"]["mean"], 3))
        values.add(f"Prop{label}Util", num(max(v["utilization"]), 3))
        values.add(f"Prop{label}UtilFirst", num(v["utilization"][0], 3))
        values.add(f"Prop{label}UtilLast", num(v["utilization"][-1], 3))
        values.add(f"Prop{label}Productivity", num(v["productivity"]["mean"], 3))
        values.add(f"Prop{label}UtilMean", num(statistics.fmean(v["utilization"]), 2))
        change = 100 * (base - v["time_on_site"]["mean"]) / base
        values.add(f"Prop{label}Change", num(change, 1))
        saving = 100 * (base_cost - v["cost"]) / base_cost
        values.add(f"Prop{label}CostSaving", num(saving, 1))
        if label == "Robot":
            values.add(
                "PropRobotCostSentence",
                cost_change_sentence(saving),
            )


def main() -> None:
    values = Values()
    builders = (
        verification,
        conditions,
        anova,
        regression,
        optimization,
        performance,
        proposals,
        tests,
    )
    for build in builders:
        try:
            build(values)
        except FileNotFoundError as error:
            print(f"пропущено {build.__name__}: {error}")
    write("values", values.text())
    print(f"таблиці й макроси записано в {GENERATED}")


if __name__ == "__main__":
    main()
