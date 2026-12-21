"""Turn a job description into requirements for matching.

Uses the same dictionary as the CV reader, so both sides of a match use the
same skill names. Rule-based; HR checks and edits the result.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from talentlens.text_extract import extract_text
from talentlens.vocab import Vocabulary, normalise

# A line that starts a "nice to have" block, or marks one line as optional.
NICE = re.compile(
    r"nice[- ]to[- ]have|would be a plus|(?:is|are|will be) a (?:big )?plus|\bplus\b:?\s*$|"
    r"preferred|desirable|bonus points|advantage|"
    r"желательно|будет плюсом|будет преимуществом|преимуществом будет|"
    r"приветствуется|плюсом будет|дополнительным плюсом|"
    r"бажано|буде плюсом|буде перевагою|артықшылы\w*|qo['‘ʻ’]shimcha afzallik|afzallik|афзаллик|"
    r"deseable|valorable|se valorar[áa]|ser[áa] un plus|un plus|souhait[ée]|appr[ée]ci[ée]|un atout|"
    r"w[üu]nschenswert|von vorteil|ein plus|desej[áa]vel|diferencial|ser[áa] um diferencial|"
    r"gradit[oa]|costituisce (?:un )?titolo preferenziale|tercih sebebi|tercihen|artı|mile widziane|"
    r"dibutuhkan nilai plus|nilai plus|diutamakan|يفضل|ميزة إضافية|वांछनीय|"
    r"артыкчылык\w*|бартарӣ\w*|üstünlük\w*|arzuolunan|artykmaçlyk\w*|مزیت|امتیاز محسوب|ترجیحا|"
    r"lợi thế|ưu tiên|is een pr[eé]|pr[eé]|pluspunt|strekt tot aanbeveling|יתרון|"
    r"ترج[یي]ح|اضافی فائدہ|অগ্রাধিকার|অতিরিক্ত যোগ্যতা|พิจารณาเป็นพิเศษ|avantaj\w*|de dorit|"
    r"επιθυμητ\w*|πλεον[έε]κτημα|θα (?:συν)?εκτιμηθ\w*|v[ýy]hodou|v[íi]t[áa]n\w*|ocen[íi]me|"
    r"უპირატესობ\w*|სასურველ\w*|ցանկալի|առավելությ\w*|"
    "优先|加分|者优先|歓迎|尚可|우대",
    re.IGNORECASE,
)
# Headings that end a "nice to have" block.
OTHER_HEADING = re.compile(
    r"^\s*(?:requirements|required|must[- ]have|qualifications|responsibilities|"
    r"what you(?:'ll| will) do|we offer|benefits|about (?:us|the role)|conditions|"
    r"требования|обязательно|обязанности|задачи|мы предлагаем|условия|о компании|"
    r"вимоги|обов['’]язки|ми пропонуємо|умови|талаптар|міндеттер|talablar|vazifalar|"
    r"requisitos|responsabilidades|ofrecemos|exigences|profil recherch[ée]|missions|nous offrons|"
    r"anforderungen|aufgaben|ihr profil|wir bieten|requisitos|atividades|oferecemos|"
    r"requisiti|responsabilit[àa]|offriamo|aranan nitelikler|gereksinimler|i[şs] tan[ıi]m[ıi]|"
    r"wymagania|obowi[ąa]zki|oferujemy|persyaratan|kualifikasi|tanggung jawab|"
    r"المتطلبات|المسؤوليات|आवश्यकताएँ|талаптар|милдеттер|талабот|вазифаҳо|t[əe]l[əe]bl[əe]r|v[əe]zif[əe]l[əe]r|"
    r"talaplar|wezipeler|الزامات|شرایط احراز|وظایف|yêu cầu|mô tả công việc|quyền lợi|eisen|functie-eisen|"
    r"wat ga je doen|wij bieden|דרישות|דרישות התפקיד|תיאור התפקיד|"
    r"ضروریات|تقاضے|اہلیت|ذمہ داریاں|প্রয়োজনীয়তা|যোগ্যতা|দায়িত্ব|คุณสมบัติ|หน้าที่ความรับผิดชอบ|สวัสดิการ|"
    r"cerin[țţt]e|responsabilit[ăa][țţt]i|oferim|beneficii|profilul candidatului|"
    r"απαιτ[ήη]σεις|προσ[όο]ντα|αρμοδι[όο]τητες|προσφ[έε]ρουμε|παροχ[έε]ς|"
    r"po[žz]adavky|po[žz]adujeme|n[áa]pl[ňn] pr[áa]ce|nab[íi]z[íi]me|co nab[íi]z[íi]me|"
    r"მოთხოვნები|მოვალეობები|ვთავაზობთ|պահանջներ|պարտականություններ|առաջարկում ենք|"
    "任职要求|岗位要求|岗位职责|工作职责|应聘资格|応募資格|必須|業務内容|자격요건|담당업무)",
    re.IGNORECASE,
)
TITLE_LABEL = re.compile(
    r"^\s*(?:job title|position|role|vacancy|должность|вакансия|позиция|посада|вакансія|lavozim|лавозим|"
    r"vakansiya|вакансия|бос орын|бос жұмыс орны|лауазым|bo['‘ʻ’]sh ish o['‘ʻ’]rni|бўш иш ўрни|vaga|"
    r"puesto|cargo|poste|stelle|position|posizione|pozisyon|stanowisko|posisi|职位|岗位|職種|직무|"
    r"кызмат орду|ҷои холӣ|v[əe]zif[əe]|vakansiya|wezipe|عنوان شغلی|موقعیت شغلی|vị trí(?: tuyển dụng)?|"
    r"functie|vacature|תפקיד|משרה|عہدہ|آسامی|পদের নাম|পদ|ตำแหน่ง(?:งาน)?|titlul postului|post(?:ul)?|"
    r"pozi[țţt]i[ae]|func[țţt]i[ae]|θ[έε]ση(?: εργασ[ίι]ας)?|(?:pracovn[íi] |n[áa]zev )?pozice|"
    r"პოზიცია|თანამდებობა|ვაკანსია|պաշտոն|հաստիք|թափուր աշխատատեղ)"
    r"\s*[:：՝\-–—]\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)
NO_EXPERIENCE = re.compile(
    r"no (?:prior )?experience (?:is )?(?:required|needed)|без опыта|опыт не требуется|"
    r"опыт не обязателен|без досвіду|tajribasiz|sin experiencia|sans exp[ée]rience|"
    r"keine (?:berufs)?erfahrung erforderlich|sem experi[êe]ncia|senza esperienza|deneyimsiz|"
    r"bez do[śs]wiadczenia|tanpa pengalaman|无需经验|経験不問|경력 무관|"
    r"тажрыйбасыз|бе таҷриба|t[əe]cr[üu]b[əe]siz|tejribesiz|بدون (?:نیاز به )?سابقه|không cần kinh nghiệm|"
    r"geen ervaring (?:nodig|vereist)|ללא ניסיון|تجربہ ضروری نہیں|بغیر تجرب\w*|"
    r"অভিজ্ঞতার প্রয়োজন নেই|অভিজ্ঞতা ছাড়া|ไม่(?:จำเป็น)?ต้องมีประสบการณ์|ไม่มีประสบการณ์ก็ได้|"
    r"f[ăa]r[ăa] experien[țţt][ăa]|nu (?:este|e) necesar[ăa] experien[țţt]a|"
    r"χωρ[ίι]ς (?:προηγο[ύυ]μενη )?εμπειρ[ίι]α|δεν απαιτε[ίι]ται εμπειρ[ίι]α|"
    r"bez (?:p[řr]edchoz[íi] )?praxe|praxe nen[íi] (?:nutn[áa]|podm[íi]nkou)|"
    r"გამოცდილების გარეშე|გამოცდილება არ არის სავალდებულო|առանց փորձի|փորձը պարտադիր չէ",
    re.IGNORECASE,
)

_N = r"(\d+(?:[.,]\d+)?)"
_RANGE = r"(?:\s*(?:-|–|—|to|до)\s*\d+)?"
_YEARS = r"\+?\s*(?:years?|yrs?)"
_LET = r"\+?\s*(?:год\w*|лет)"
_YEARS_WORDS = (
    r"(?:años|ans|jahre?n?|anos|anni|y[ıi]l|lat|років|рок\w*|жыл\w*|yil\w*|йил\w*|tahun|سنوات|साल|वर्ष|"
    r"сол\w*|il|ýyl\w*|سال|năm|jaar|שנ\w*|বছর\S*|ปี|ani|an|χρ[όο]νι\w*|χρ[όο]νων|[έε]τη|ετ[ώω]ν|"
    r"let|rok\w*|წ(?:ე)?ლ\w*|տար(?:ի|վա)\w*)"
    # a word, not the start of one ("2 analysts" is not "2 ani"); Thai has no spaces between words
    r"(?![A-Za-z\u00C0-\u024F\u0370-\u03FF\u0400-\u052F\u0530-\u058F\u10A0-\u10FF])"
)
_EXPERIENCE_WORDS = (
    r"(?:experiencia|expérience|experiência|esperienza|berufserfahrung|erfahrung|deneyim\w*|"
    r"doświadczeni\w*|досвід\w*|тәжірибе\w*|tajriba\w*|тажриба\w*|pengalaman|خبرة|अनुभव|"
    r"тажрыйба\w*|таҷриба\w*|t[əe]cr[üu]b[əe]\w*|tejribe\w*|سابقه|تجرب\w*|kinh nghiệm|\w*ervaring|ניסיון|"
    r"অভিজ্ঞতা|ประสบการณ์|experien[țţt][ăae]\w*|εμπειρ[ίι]\w*|prax\w*|zku[šs]enost\w*|გამოცდილებ\w*|փորձ\w*)"
)
MIN_EXPERIENCE = [
    # "al menos 3 años", "minimum 3 ans", "mindestens 3 Jahre", "pelo menos 3 anos",
    # "almeno 3 anni", "en az 3 yıl", "co najmniej 3 lata", "щонайменше 3 роки", "minimal 3 tahun"
    re.compile(
        rf"(?:al menos|m[íi]nim[oa](?: de)?|au moins|minimum|mindestens|pelo menos|almeno|en az|"
        rf"co najmniej|minimum|щонайменше|не менше|kamida|камида|кемінде|кем дегенде|minimal|"
        rf"кеминде|жок дегенде|на камтар аз|ҳадди ақал|[əe]n az[ıi]|azyndan|حداقل|ít nhất|tối thiểu|minimaal|"
        rf"ten minste|לפחות|کم از کم|কমপক্ষে|ন্যূনতম|อย่างน้อย|minim(?:um)?|cel pu[țţt]in|"
        rf"τουλ[άα]χιστον|minim[áa]ln[ěe]|alespo[ňn]|nejm[ée]n[ěe]|მინიმუმ|არანაკლებ|առնվազն)\s*{_N}\+?\s*{_YEARS_WORDS}",
        re.I,
    ),
    # "4 años de experiencia", "experiencia mínima de 4 años", "3 Jahre Berufserfahrung", "досвід від 2 років"
    # "2 жыл жұмыс тәжірибесі", "3 yillik ish tajribasi": a word or two may come in between
    re.compile(rf"{_N}{_RANGE}\+?\s*{_YEARS_WORDS}\s+(?:de\s+|d['’]\s*)?(?:\w+\s+){{0,2}}?{_EXPERIENCE_WORDS}", re.I),
    re.compile(rf"{_EXPERIENCE_WORDS}[^\n\d]{{0,40}}?{_N}{_RANGE}\+?\s*{_YEARS_WORDS}", re.I),
    re.compile(rf"{_N}\s*年以上", re.I),
    re.compile(rf"(?:经验|経験|경력)\s*[:：]?\s*{_N}\s*(?:年|년)", re.I),
    re.compile(rf"(?:at least|minimum(?: of)?|min\.?|over|more than)\s*{_N}{_YEARS}", re.I),
    re.compile(rf"{_N}{_RANGE}{_YEARS}['’]?\s+(?:of\s+)?(?:[a-z-]+\s+){{0,3}}?experience", re.I),
    re.compile(rf"experience[^\n\d]{{0,40}}?{_N}{_RANGE}{_YEARS}", re.I),
    re.compile(rf"опыт\w*[^\n\d]{{0,40}}?{_N}{_RANGE}{_LET}", re.I),
    re.compile(rf"(?:от|не менее|более|минимум)\s*{_N}{_LET}", re.I),
    re.compile(rf"{_N}{_RANGE}{_LET}\s+опыт\w*", re.I),
]


def _clean(line: str) -> str:
    return line.strip().strip("*#•-–— \t")


def _is_nice_heading(line: str, vocab: Vocabulary) -> bool:
    """'Nice to have:' starts a block; 'Tableau is a plus' is a single line."""
    line = _clean(line)
    if line.endswith(":"):
        return len(line) <= 60
    return len(line.split()) <= 4 and not vocab.find_skills(line)


def find_title(text: str) -> str:
    labelled = TITLE_LABEL.search(text)
    if labelled:
        return labelled.group(1).strip()
    for line in text.split("\n"):
        line = _clean(line)
        if line:
            if len(line) <= 80 and not OTHER_HEADING.match(line) and not NICE.search(line):
                return line
            break
    return ""


def find_min_experience(text: str) -> float | None:
    """Lowest number of years the text asks for; 0 if it says none is needed."""
    if NO_EXPERIENCE.search(text):
        return 0.0
    for pattern in MIN_EXPERIENCE:
        m = pattern.search(text)
        if m:
            return float(m.group(1).replace(",", "."))
    return None


def split_must_nice(text: str, vocab: Vocabulary) -> tuple[str, str]:
    """Separate text into (required part, nice-to-have part)."""
    must, nice = [], []
    in_nice = False
    for line in text.split("\n"):
        if NICE.search(line):
            if _is_nice_heading(line, vocab):
                in_nice = True  # a heading such as "Nice to have:"
            else:
                nice.append(line)  # one line such as "Tableau is a plus"
                continue
        elif OTHER_HEADING.match(_clean(line)):
            in_nice = False
        (nice if in_nice else must).append(line)
    return "\n".join(must), "\n".join(nice)


@dataclass
class ParsedJob:
    title: str = ""
    must_skills: list[str] = field(default_factory=list)
    nice_skills: list[str] = field(default_factory=list)
    languages: list[tuple[str, str | None]] = field(default_factory=list)
    min_experience: float = 0.0
    notes: list[str] = field(default_factory=list)  # codes, translated in the app


def parse_job(text: str, vocab: Vocabulary) -> ParsedJob:
    text = normalise(text)
    must_text, nice_text = split_must_nice(text, vocab)
    must = vocab.find_skills(must_text)
    nice = [s for s in vocab.find_skills(nice_text) if s not in must]
    years = find_min_experience(text)

    job = ParsedJob(
        title=find_title(text),
        must_skills=must,
        nice_skills=nice,
        # A language under "nice to have" is not required: it must not cost anyone points.
        languages=vocab.find_languages(must_text),
        min_experience=years or 0.0,
    )
    if not must and not nice:
        job.notes.append("no_skills")
    if years is None:
        job.notes.append("no_experience")
    if not job.languages:
        job.notes.append("no_languages")
    return job


def parse_job_file(filename: str, content: bytes, vocab: Vocabulary) -> tuple[ParsedJob, str]:
    """Read a job description file. Returns (requirements, full text). Raises UnreadableFile."""
    text = extract_text(filename, content)
    return parse_job(text, vocab), text
