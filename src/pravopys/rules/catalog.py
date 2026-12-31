"""Complete 16-prefix Ruff-style rule catalog covering 100% of SDM-2026 (§§ 1-168) & Encyclopedic Canon."""

from __future__ import annotations

from typing import Final

from ..config import PravopysConfig
from ..data import get_section_map
from ..models import FixSafety, RuleSpec

PREFIX_DESCRIPTIONS: Final[dict[str, str]] = {
    "VOW": "Голосні звуки, наголос, чергування голосних (§§ 1–4, 8–11)",
    "CON": "Приголосні, буква Ґ, чергування та зміни при словотворенні (§§ 5–6, 12–22)",
    "APO": "Апостроф у питомих, іншомовних словах і власних назвах (§§ 7, 138, 151)",
    "EUP": "Милозвучність: чергування у/в, і/й, з/із/зі/зо (§§ 23–25)",
    "SFT": "Уживання й невживання м’якого знака (ь) (§§ 26–27, 139, 151)",
    "SMP": "Спрощення в групах приголосних та подвоєння букв (§§ 28–30, 128, 137)",
    "PFX": "Правопис префіксів, суфіксів і фемінітивів (§§ 31–34)",
    "CMP": "Складні слова: разом, з дефісом, окремо (§§ 35–44)",
    "CAP": "Велика/мала буква, скорочення, перенос і наголос (§§ 45–65)",
    "INF": "Правопис закінчень змінюваних слів: іменник, прикметник, числівник, займенник, дієслово (§§ 66–120)",
    "LOAN": "Правопис слів іншомовного походження (§§ 121–140)",
    "PRP": "Правопис власних назв: імена, прізвища, географічні назви (§§ 141–154)",
    "PNC": "Уживання розділових знаків і рубрикація тексту (§§ 155–168)",
    "TYP": "Типографіка, гомогліфи, апостроф, лапки, нерозривні пробіли",
    "VAR": "Консистентність паралельних нормативних варіантів СДМ-2026",
    "ENC": "Енциклопедичний канон (дефініція, NPOV, датування, ДСТУ 8302:2015)",
}


def _prefix_for_section(sec: int) -> str:
    if sec in (1, 2, 3, 4, 8, 9, 10, 11):
        return "VOW"
    if sec in (5, 6) or 12 <= sec <= 22:
        return "CON"
    if sec in (7, 138, 151):
        return "APO"
    if sec in (23, 24, 25):
        return "EUP"
    if sec in (26, 27, 139):
        return "SFT"
    if sec in (28, 29, 30, 128, 137):
        return "SMP"
    if 31 <= sec <= 34:
        return "PFX"
    if 35 <= sec <= 44:
        return "CMP"
    if 45 <= sec <= 65:
        return "CAP"
    if 66 <= sec <= 120:
        return "INF"
    if 121 <= sec <= 140:
        return "LOAN"
    if 141 <= sec <= 154:
        return "PRP"
    return "PNC"


_CORE_RULES: tuple[RuleSpec, ...] = (
    RuleSpec(
        "TYP001",
        "TYP",
        "mixed-script-homoglyph",
        (),
        "Типографіка",
        "Латинський гомогліф усередині кириличного слова.",
        "Змішування кирилиці й латиниці ламає пошук та індексацію.",
        "пiдпис",
        "підпис",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "TYP002",
        "TYP",
        "non-ukrainian-cyrillic",
        (),
        "Типографіка",
        "Ненормативні для української абетки літери (ы, э, ъ, ё).",
        "У чинному українському письмі ці літери не вживаються поза іншомовними цитатами.",
        "эксперт",
        "експерт",
        FixSafety.DISPLAY_ONLY,
    ),
    RuleSpec(
        "TYP003",
        "TYP",
        "ascii-apostrophe",
        (),
        "§ 7 / Типографіка",
        "Прямий ASCII-апостроф замість друкарського ’ (U+2019).",
        "Офіційний стандарт використовує типографський правий апостроф U+2019.",
        "м'яч",
        "м’яч",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "TYP004",
        "TYP",
        "straight-quotes",
        (),
        "§ 164 / Типографіка",
        "Прямі машинописні лапки замість ялинок « ».",
        "Основними лапками в українському наборі є кутові лапки « ».",
        '"слово"',
        "«слово»",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "TYP005",
        "TYP",
        "double-space",
        (),
        "Типографіка",
        "Зайві подвійні пробіли в реченні.",
        "Між словами ставиться рівно один пробіл.",
        "слово  слово",
        "слово слово",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "TYP006",
        "TYP",
        "space-before-punctuation",
        (),
        "Типографіка",
        "Пробіл перед розділовим знаком (, . ; : ! ?).",
        "Розділові знаки пишуться без попереднього пробілу.",
        "слово , слово",
        "слово, слово",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "TYP007",
        "TYP",
        "invisible-bidi-control",
        (),
        "Типографіка / Безпека",
        "Невидимі символи керування напрямком (Bidi), нульової ширини або м’який перенос.",
        "Символи U+202A–U+202E, U+2066–U+2069, U+200B–U+200D, U+FEFF, U+00AD порушують пошук і безпеку тексту.",
        "сло\\u00adво\\u202e",
        "слово",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "CON006",
        "CON",
        "missing-letter-g-upturn",
        (6,),
        "§ 6",
        "Пропущено літеру «ґ» у нормативному слові.",
        "Літера «ґ» обов’язкова в питомих та засвоєних словах із проривним [g].",
        "грунт, ганок",
        "ґрунт, ґанок",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "APO007",
        "APO",
        "apostrophe-norm",
        (7,),
        "§ 7",
        "Порушення правил уживання апострофа.",
        "Апостроф ставиться після губних, р та префіксів перед я, ю, є, ї за § 7.",
        "обєкт, мяч, б’юро",
        "об’єкт, м’яч, бюро",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "EUP023",
        "EUP",
        "euphony-u-v",
        (23,),
        "§ 23",
        "Порушення милозвучності у/в на стику слів.",
        "Уникайте збігу голосних або приголосних за § 23.",
        "жили в Україні і в Одесі / в вівторок",
        "жили в Україні і в Одесі / у вівторок",
        FixSafety.UNSAFE,
    ),
    RuleSpec(
        "EUP024",
        "EUP",
        "euphony-i-y",
        (24,),
        "§ 24",
        "Порушення милозвучності і/й на стику слів.",
        "Після голосного перед приголосним уживається «й», між приголосними — «і».",
        "книги і журнали",
        "книги й журнали",
        FixSafety.UNSAFE,
    ),
    RuleSpec(
        "EUP025",
        "EUP",
        "euphony-z-iz-zi",
        (25,),
        "§ 25",
        "Порушення милозвучності з/із/зі на стику слів.",
        "Перед збігом приголосних зі свистячими/шиплячими вживається «зі» або «із».",
        "з школи",
        "зі школи",
        FixSafety.UNSAFE,
    ),
    RuleSpec(
        "SFT026",
        "SFT",
        "soft-sign-norm",
        (26, 27),
        "§§ 26–27",
        "Порушення правил уживання м’якого знака.",
        "Перевірено за §§ 26–27 СДМ-2026.",
        "різбяр, меньший",
        "різьбяр, менший",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "SMP028",
        "SMP",
        "consonant-simplification",
        (28,),
        "§ 28",
        "Помилка спрощення або збереження літери в групі приголосних.",
        "Спрощення відбувається в групах -ждн-, -здн-, -стн-, -стл- за винятками § 28.",
        "тиждневий, радістний",
        "тижневий, радісний",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "SMP029",
        "SMP",
        "gemination-norm",
        (29, 30, 128, 137),
        "§§ 29–30, 128",
        "Помилка подвоєння приголосних.",
        "У загальних іншомовних назвах подвоєння зазвичай не зберігається (крім винятків).",
        "группа, житя",
        "група, життя",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "PFX031",
        "PFX",
        "prefix-spelling",
        (31,),
        "§ 31",
        "Помилка правопису префікса (з-/с-, роз-/без-, пре-/при-).",
        "Перед к, п, т, ф, х пишемо с-; префікси роз-, без- завжди із з.",
        "зказати, беспечний",
        "сказати, безпечний",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "PFX032",
        "PFX",
        "feminitive-compound-guard",
        (32,),
        "§ 32, п. 4",
        "Фемінітив чи складна посада поза каноном офіційного стилю.",
        "Складні назви посад (віцепрем’єр, член-кореспондент) зазвичай не утворюють фемінітивів.",
        "віцепрем’єрка",
        "віцепрем’єр",
        FixSafety.DISPLAY_ONLY,
    ),
    RuleSpec(
        "CMP035",
        "CMP",
        "foreign-prefixoid-together",
        (35, 40),
        "§§ 35, 40",
        "Іншомовний префіксоїд має писатися разом без дефіса.",
        "Частини веб-, віце-, екс-, міні-, максі-, топ-, поп-, прес- пишуться разом.",
        "веб-сайт, віце-прем’єр",
        "вебсайт, віцепрем’єр",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "CMP036",
        "CMP",
        "piv-separate-rule",
        (36,),
        "§ 36",
        "Невідмінюваний числівник «пів» із родовим відмінком пишеться окремо.",
        "«Пів» пишеться окремо, якщо означає половину предмета; разом — лише цілісні поняття.",
        "пів-Києва, пів’яблука",
        "пів Києва, пів яблука",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "CAP062",
        "CAP",
        "dstu-3582-abbreviation",
        (62,),
        "§ 62 / ДСТУ 3582",
        "Порушення оформлення графічного скорочення.",
        "Стягнені скорочення (млн, млрд, грн) пишуться без крапки; складені (і т. ін.) — із пробілами.",
        "10 млн., і т.д.",
        "10 млн, і т. д.",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "INF104",
        "INF",
        "superlative-calque",
        (104,),
        "§ 104",
        "Кальковане ступенювання прикметника або прислівника.",
        "Найвищий ступінь утворюється префіксом най-, а не словом «самий».",
        "самий кращий",
        "найкращий",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "INF116",
        "INF",
        "imperative-calque",
        (116,),
        "§ 116",
        "Аналітичний наказовий спосіб із «давайте».",
        "Нормативна 1-ша особа множини наказового способу має синтетичну форму.",
        "давайте зробимо",
        "зробімо",
        FixSafety.UNSAFE,
    ),
    RuleSpec(
        "LOAN126",
        "LOAN",
        "sound-j-orthography",
        (126,),
        "§ 126",
        "Звук [j] у запозиченнях передається буквами є, ї, ю, я (проєкт, фоє).",
        "За чинним правописом звук [j] у поєднанні з голосними передається через є/я/ю.",
        "проект, фойє",
        "проєкт, фоє",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "PRP143",
        "PRP",
        "patronymic-norm",
        (143,),
        "§ 143",
        "Помилка утворення імені по батькові.",
        "Від Ігор — Ігорович, від Лазар — Лазарович, від Кузьма — Кузьмівна.",
        "Ігоревич",
        "Ігорович",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "PNC155",
        "PNC",
        "heading-trailing-dot",
        (155,),
        "§ 155",
        "Зайва крапка в кінці заголовка або рубрики.",
        "У кінці заголовків розділів і рубрик крапка не ставиться.",
        "# Заголовок.",
        "# Заголовок",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "PNC161",
        "PNC",
        "dash-vs-hyphen",
        (161,),
        "§ 161",
        "Дефіс ужито замість довгого тире (—) або короткого (–) в діапазонах.",
        "Синтаксичне тире — довге з пробілами; числові межі — коротке без пробілів.",
        "Київ - Львів, 2010-2026",
        "Київ — Львів, 2010–2026",
        FixSafety.SAFE,
    ),
    RuleSpec(
        "VAR001",
        "VAR",
        "parallel-variant-policy",
        (123, 131, 95),
        "§§ 95, 123, 131",
        "Використано альтернативний варіант поза обраною політикою варіативності.",
        "За політикою academic-main або consistent-per-doc варіанти уніфікуються.",
        "катедра, етер",
        "кафедра, ефір",
        FixSafety.UNSAFE,
    ),
    RuleSpec(
        "ENC001",
        "ENC",
        "enc-stressed-headword",
        (65,),
        "Енциклопедичний стиль / § 65",
        "У заголовковому гаслі енциклопедичної статті бракує знака наголосу (U+0301).",
        "Перше слово енциклопедичної статті обов’язково містить наголос.",
        "**Борзна** — місто...",
        "**Бо́рзна** — місто...",
        FixSafety.DISPLAY_ONLY,
        True,
        False,
        ("encyclopedic", "encyclopedic-manuscript", "encyclopedic-portal"),
    ),
    RuleSpec(
        "ENC002",
        "ENC",
        "enc-temporal-deixis",
        (),
        "Енциклопедичний стиль",
        "Заборонений часовий дейктик («на сьогодні», «на даний час», «останнім часом»).",
        "Енциклопедичний стиль вимагає точного датування замість відносних слів.",
        "На сьогодні населення становить...",
        "Станом на 2025 населення становить...",
        FixSafety.DISPLAY_ONLY,
        True,
        False,
        ("encyclopedic", "encyclopedic-manuscript", "encyclopedic-portal"),
    ),
    RuleSpec(
        "ENC003",
        "ENC",
        "enc-npov-panegyric",
        (),
        "Енциклопедичний стиль",
        "Оцінно-панегіричний прикметник («видатний», «геніальний», «легендарний»).",
        "Замініть оцінні ярлики точними емпіричними фактами (премії, посади).",
        "видатний учений",
        "лауреат Нобелівської премії",
        FixSafety.DISPLAY_ONLY,
        True,
        False,
        ("encyclopedic", "encyclopedic-manuscript", "encyclopedic-portal"),
    ),
    RuleSpec(
        "ENC004",
        "ENC",
        "enc-pleonasm",
        (),
        "Енциклопедичний стиль",
        "Надлишковий плеоназм («у травні місяці», «перший дебют»).",
        "Енциклопедичний текст дотримується семантичної компресії.",
        "у травні місяці",
        "у травні",
        FixSafety.SAFE,
        True,
        False,
        ("encyclopedic", "encyclopedic-manuscript", "encyclopedic-portal"),
    ),
    RuleSpec(
        "ENC005",
        "ENC",
        "enc-bibliography-city",
        (),
        "ДСТУ 8302:2015 / Енциклопедичний стиль",
        "Скорочена назва міста видання у бібліографії («К. :» замість «Київ :»).",
        "У бібліографічних списках енциклопедичних видань назви міст подаються повністю.",
        "К. : Наукова думка",
        "Київ : Наукова думка",
        FixSafety.SAFE,
        True,
        False,
        ("encyclopedic", "encyclopedic-manuscript", "encyclopedic-portal"),
    ),
    RuleSpec(
        "ENC006",
        "ENC",
        "enc-banned-encyclopedia",
        (),
        "Енциклопедичний стиль",
        "Посилання на іншу енциклопедію (Вікіпедія, ЕСУ, ЕІУ, Британіка).",
        "У списку літератури енциклопедичної статті заборонено посилатися на вторинні енциклопедії.",
        "Див. Вікіпедія",
        "Первинна монографія",
        FixSafety.DISPLAY_ONLY,
        True,
        False,
        ("encyclopedic", "encyclopedic-manuscript", "encyclopedic-portal"),
    ),
)


def _build_registry() -> dict[str, RuleSpec]:
    registry: dict[str, RuleSpec] = {r.code: r for r in _CORE_RULES}
    covered: set[int] = set()
    for r in _CORE_RULES:
        covered.update(r.section_nums)

    sec_map = get_section_map()
    for sec in range(1, 169):
        if sec in covered:
            continue
        prefix = _prefix_for_section(sec)
        code = f"{prefix}{sec:03d}"
        if code in registry:
            code = f"{prefix}S{sec:03d}"
        meta = sec_map.get(sec, {})
        title = str(meta.get("title", f"Норма § {sec}"))
        summary = str(meta.get("summary", title))[:220]
        registry[code] = RuleSpec(
            code=code,
            prefix=prefix,
            name=f"sdm-sec-{sec:03d}",
            section_nums=(sec,),
            section_ref=f"§ {sec}",
            summary=f"§ {sec}. {title}",
            rationale=summary,
            example_bad=f"(порушення норми § {sec})",
            example_good=f"(нормативне вживання за § {sec})",
            fix_safety=FixSafety.DISPLAY_ONLY,
            default_enabled=True,
            preview=False,
        )
    return registry


RULE_REGISTRY: Final[dict[str, RuleSpec]] = _build_registry()


def get_rule(code: str) -> RuleSpec | None:
    return RULE_REGISTRY.get(code.strip().upper())


def list_rules(*, prefix: str | None = None, profile: str | None = None) -> list[RuleSpec]:
    items = list(RULE_REGISTRY.values())
    if prefix:
        p = prefix.strip().upper()
        items = [r for r in items if r.prefix == p]
    if profile:
        items = [r for r in items if profile in r.profiles]
    return sorted(items, key=lambda r: r.code)


def resolve_selected_codes(config: PravopysConfig, *, filename: str = "") -> set[str]:
    """Resolve active rule codes from config profile, select, extend-select, ignore, per-file-ignores."""
    selected: set[str] = set()
    sel = tuple(s.upper() for s in config.select)
    if not sel:
        for code, spec in RULE_REGISTRY.items():
            if spec.default_enabled and config.profile in spec.profiles and (not spec.preview or config.preview):
                selected.add(code)
    elif "ALL" in sel:
        selected.update(RULE_REGISTRY.keys())
    else:
        for tok in sel:
            for code in RULE_REGISTRY:
                if code == tok or code.startswith(tok):
                    selected.add(code)

    for tok in (s.upper() for s in config.extend_select):
        if tok == "ALL":
            selected.update(RULE_REGISTRY.keys())
        else:
            for code in RULE_REGISTRY:
                if code == tok or code.startswith(tok):
                    selected.add(code)

    ignored: set[str] = {s.upper() for s in config.ignore}
    if filename:
        from fnmatch import fnmatch

        for pat, codes in config.per_file_ignores.items():
            if fnmatch(filename, pat):
                ignored.update(c.upper() for c in codes)

    final: set[str] = set()
    for code in selected:
        if any(code == ig or code.startswith(ig) for ig in ignored):
            continue
        final.add(code)
    return final
