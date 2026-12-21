"""Read a CV's text into candidate fields.

Rule-based: name, desired position, contacts, years of experience, skills
and languages with levels. Results can be wrong, so the app always shows
them to HR for checking before they are saved.

Age, gender, photo, marital status and similar details are deliberately
not extracted: they must not influence candidate selection.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from talentlens.text_extract import extract
from talentlens.vocab import Vocabulary, format_languages, normalise

# Section headings in the main languages. A heading is a line on its own.
SECTION_HEADINGS = {
    "experience": [
        r"(?:work |professional )?experience", r"employment(?: history)?", r"work history",
        r"опыт работы", r"опыт", r"трудовая деятельность", r"места работы", r"досвід роботи", r"досвід",
        r"жұмыс тәжірибесі", r"ish tajribasi", r"mehnat faoliyati",
        r"experiencia(?: laboral| profesional)?", r"exp[ée]rience(?:s)?(?: professionnelle(?:s)?)?",
        r"berufserfahrung", r"beruflicher werdegang", r"experi[êe]ncia(?: profissional)?",
        r"esperienz[ae](?: lavorativ[ae]| professional[ei])?", r"i[şs] deneyimi", r"deneyim",
        r"do[śs]wiadczenie(?: zawodowe)?", r"pengalaman(?: kerja)?", r"الخبرة(?: العملية| المهنية)?",
        r"कार्य अनुभव", r"अनुभव", "工作经历", "工作经验", "職歴", "職務経歴", "경력", "경력 사항",
        r"иш тажрыйбасы", r"тажрыйба", r"таҷрибаи корӣ", r"фаъолияти меҳнатӣ", r"таҷриба",
        r"i[şs] t[əe]cr[üu]b[əe]si", r"t[əe]cr[üu]b[əe]", r"[əe]m[əe]k f[əe]aliyy[əe]ti", r"i[şs] tejribesi", r"tejribe",
        r"zähmet ýoly", r"سوابق (?:کاری|شغلی)", r"سابقه (?:کاری|کار)", r"تجربه (?:کاری|کار)", r"تجربیات",
        r"kinh nghiệm(?: làm việc)?", r"werkervaring", r"ervaring", r"loopbaan", r"ניסיון(?: תעסוקתי| מקצועי)?",
    ],
    "education": [
        r"education", r"courses", r"образование", r"курсы", r"повышение квалификации", r"освіта",
        r"білімі", r"ta['‘ʻ]lim", r"educaci[óo]n", r"formaci[óo]n(?: acad[ée]mica)?", r"formation",
        r"[ée]ducation", r"ausbildung", r"bildungsweg", r"studium", r"educa[çc][ãa]o", r"forma[çc][ãa]o",
        r"istruzione", r"formazione", r"e[ğg]itim", r"wykszta[łl]cenie", r"pendidikan", r"التعليم",
        r"शिक्षा", "教育背景", "教育经历", "学歴", "학력",
        r"билими?", r"маълумот", r"таҳсилот", r"t[əe]hsil", r"bilimi?", r"تحصیلات", r"سوابق تحصیلی",
        r"học vấn", r"trình độ học vấn", r"opleiding(?:en)?", r"onderwijs", r"השכלה",
    ],
    "skills": [
        r"(?:key |technical |core |top )?skills", r"(?:ключевые |профессиональные )?навыки", r"компетенции",
        r"it[- ]kenntnisse", r"edv[- ]kenntnisse", r"ko['‘ʻ’]nikmalar", r"кўникмалар", r"compétences clés",
        r"навички", r"дағдылар", r"ko['‘ʻ]nikmalar", r"habilidades", r"competencias", r"comp[ée]tences",
        r"kenntnisse", r"f[äa]higkeiten", r"kompetenzen", r"compet[êe]ncias", r"competenze",
        r"yetenekler", r"beceriler", r"umiej[ęe]tno[śs]ci", r"keahlian", r"keterampilan", r"المهارات",
        r"कौशल", "技能", "专业技能", "スキル", "기술", "보유 기술",
        r"көндүмдөр", r"малакаҳо", r"bacar[ıi]qlar", r"endikler", r"başarnyklar", r"مهارت[\u200c ]?ها",
        r"kỹ năng", r"vaardigheden", r"competenties", r"כישורים", r"מיומנויות",
    ],
    "languages": [
        r"languages?", r"language skills", r"языки", r"знание языков", r"владение языками",
        r"иностранные языки", r"мови", r"знання мов", r"тілдер", r"tillar", r"til bilish",
        r"idiomas", r"langues", r"sprachen", r"sprachkenntnisse", r"l[íi]nguas", r"lingue",
        r"diller", r"yabanc[ıi] dil(?:ler)?", r"j[ęe]zyki(?: obce)?", r"bahasa", r"اللغات",
        r"भाषाएँ", r"भाषाएं", "语言能力", "语言", "語学", "語学力", "언어", "외국어",
        r"тилдер", r"забонҳо", r"dill[əe]r", r"dil bilikl[əe]ri", r"زبان[\u200c ]?ها", r"زبان[\u200c ]?های خارجی",
        r"ngoại ngữ", r"ngôn ngữ", r"talen(?:kennis)?", r"שפות",
    ],
    "position": [
        r"desired position", r"objective", r"желаемая должность(?: и зарплата)?", r"бажана посада",
        r"puesto deseado", r"poste (?:recherch[ée]|souhait[ée])", r"wunschposition", r"cargo pretendido",
        r"hedef pozisyon", "求职意向", "希望職種", "희망 직무",
    ],
    "other": [
        r"summary", r"profile", r"about(?: me)?", r"contacts?", r"обо мне", r"о себе",
        r"certifications?", r"honou?rs(?:-| and | & )awards", r"publications", r"personal (?:details|information|data)",
        r"persönliche daten", r"личные данные", r"shaxsiy ma['‘ʻ’]lumotlar", r"données personnelles", r"datos personales",
        r"ki[şs]isel bilgiler", r"dane osobowe", r"dados pessoais", r"dati personali", r"жеке мәліметтер",
        r"контакты", r"контактная информация", r"certificates?", r"сертификаты", r"projects?",
        r"проекты", r"interests", r"интересы", r"хобби", r"дополнительная информация",
        r"additional information", r"рекомендации", r"references", r"про себе", r"контакти",
        r"perfil", r"resumen", r"contacto", r"profil", r"[àa] propos", r"kontakt", r"sobre mim",
        r"contatti", r"profilo", r"hakk[ıi]mda", r"ileti[şs]im", r"o mnie", r"tentang saya",
        r"نبذة", r"معلومات الاتصال", "个人简介", "自我评价", "联系方式", "自己PR", "連絡先", "자기소개", "연락처",
        r"өзүм жөнүндө", r"байланыш", r"дар бораи худ", r"тамос", r"haqq[ıi]mda", r"[əe]laq[əe]", r"şəxsi məlumatlar",
        r"özüm barada", r"habarlaşmak üçin", r"درباره من", r"اطلاعات (?:تماس|شخصی|فردی)", r"thông tin (?:cá nhân|liên hệ)",
        r"giới thiệu bản thân", r"profiel", r"over mij", r"contactgegevens", r"persoonlijke gegevens",
        r"פרטים אישיים", r"פרטי קשר", r"על עצמי", r"תקציר",
    ],
}
_HEADING_RE = {
    kind: re.compile(rf"^\s*(?:{'|'.join(p)})\s*[:：]?\s*$", re.IGNORECASE)
    for kind, p in SECTION_HEADINGS.items()
}

# Month names by their first three letters. Where languages disagree on an
# abbreviation the month is left out and only the year is used.
MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    "янв": 1, "фев": 2, "мар": 3, "апр": 4, "май": 5, "мая": 5, "июн": 6,
    "июл": 7, "авг": 8, "сен": 9, "окт": 10, "ноя": 11, "дек": 12,
    "січ": 1, "лют": 2, "бер": 3, "кві": 4, "тра": 5, "чер": 6, "лип": 7, "сер": 8,
    "вер": 9, "жов": 10, "лис": 11, "гру": 12,
    "ene": 1, "abr": 4, "ago": 8, "dic": 12, "set": 9, "out": 10, "dez": 12,
    "fév": 2, "fev": 2, "avr": 4, "mai": 5, "aoû": 8, "aou": 8, "déc": 12, "mär": 3, "okt": 10,
    "gen": 1, "mag": 5, "giu": 6, "lug": 7, "ott": 10,
    "oca": 1, "şub": 2, "nis": 4, "haz": 6, "tem": 7, "ağu": 8, "eyl": 9, "eki": 10, "kas": 11, "ara": 12,
    "sty": 1, "kwi": 4, "cze": 6, "sie": 8, "wrz": 9, "paź": 10, "lis": 11, "gru": 12,
    "yan": 1, "fev": 2, "avg": 8, "sen": 9, "noy": 11, "dek": 12,
    # Kazakh
    "қаң": 1, "ақп": 2, "нау": 3, "сәу": 4, "мам": 5, "мау": 6, "шіл": 7, "там": 8, "қыр": 9,
    "қаз": 10, "қар": 11, "жел": 12,
    # Azerbaijani, Turkmen, Dutch
    "avq": 8, "ýan": 1, "few": 2, "maý": 5, "awg": 8, "noý": 11, "maa": 3, "mei": 5,
    # Hebrew
    "ינו": 1, "פבר": 2, "מרץ": 3, "אפר": 4, "מאי": 5, "יונ": 6, "יול": 7, "אוג": 8, "ספט": 9, "אוק": 10,
    "נוב": 11, "דצמ": 12,
    # Persian names of the Western months
    "ژان": 1, "فور": 2, "مار": 3, "آور": 4, "سپت": 9, "اکت": 10, "نوا": 11, "دسا": 12,
}
# Months whose first three letters are shared by two months.
MONTHS_FULL = {
    "iyun": 6, "iyul": 7, "июнь": 6, "июль": 7, "juin": 6, "juillet": 7, "juil": 7,
    "junio": 6, "julio": 7, "junho": 6, "julho": 7, "juni": 6, "juli": 7,
    "мамыр": 5, "маусым": 6, "қазан": 10, "қараша": 11, "march": 3, "may": 5, "mart": 3,
    "iýun": 6, "iýul": 7, "مه": 5, "ژوئن": 6, "ژوئیه": 7, "اوت": 8,
}


def _date(prefix: str) -> str:
    """'Mar 2019', 'март 2019', '03/2019', '03.2019' or just '2019'."""
    month = r"[^\W\d_]{3,10}\.?|\d{1,2}"
    return rf"(?:(?P<{prefix}m>{month})[\s./-]*)?(?P<{prefix}y>(?:19|20)\d{{2}})"


_PRESENT = (
    r"present|current|now|today|till now|to date|"
    r"(?:по )?настоящее время|по наст\.? ?вр\.?|н\.\s?в\.|сейчас|текущее время|"
    r"теперішній час|дотепер|қазіргі уақыт\w*|hozirgi vaqt\w*|hozirgacha|"
    r"actualidad|presente|actual|aujourd['’]hui|pr[ée]sent|heute|aktuell|bis heute|atual|atualmente|"
    r"oggi|in corso|g[üu]n[üu]m[üu]z|halen|devam ediyor|obecnie|sekarang|"
    r"至今|现在|現在|현재|حتى الآن|الآن|वर्तमान|"
    r"азыркы (?:убак|күн)\w*(?: чейин)?|то имрӯз|то ҳол|ҳоло|hal-haz[ıi]rda|haz[ıi]rda|indiy[əe]d[əe]k|"
    r"bu g[üu]n[əe] q[əe]d[əe]r|häzirki wagt\w*(?: çenli)?|şu wagta çenli|تا ?کنون|کنون|اکنون|"
    r"hiện (?:tại|nay)|nay|heden|nu|היום|כיום"
)
_RANGE_SEP = r"-|–|—|~|〜|to|по|until|till|bis|à|a|até|al|hasta|до|то|tot|t/m|تا|עד|đến"
DATE_RANGE = re.compile(
    rf"(?<!\d){_date('s')}\s*(?:{_RANGE_SEP})\s*"
    rf"(?:(?P<present>{_PRESENT})|{_date('e')})(?!\d)",
    re.IGNORECASE,
)

_NUM = r"(\d+(?:[.,]\d+)?)"
STATED_EXPERIENCE = [
    re.compile(rf"{_NUM}\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:[a-z-]+\s+){{0,3}}?experience", re.I),
    # "5 años de experiencia", "5 ans d'expérience", "5 Jahre Berufserfahrung",
    # "5 anos de experiência", "5 anni di esperienza", "5 yıl deneyim", "5 lat doświadczenia",
    # "5 років досвіду", "5 жыл тәжірибе", "5 yil tajriba", "5 tahun pengalaman", "5年工作经验"
    re.compile(
        rf"{_NUM}\+?\s*(?:años|ans|jahre?|anos|anni|y[ıi]l(?:l[ıi]k)?|lat|років|рок\w*|жыл\w*|yil\w*|tahun|سنوات|साल|वर्ष)"
        r"\s+(?:de\s+|d['’]\s*|di\s+)?(?:\w+\s+){0,2}?"
        r"(?:experiencia|exp[ée]rience|\w*erfahrung|experi[êe]ncia|esperienza|deneyim\w*|do[śs]wiadczeni\w*|"
        r"досвід\w*|тәжірибе\w*|tajriba\w*|pengalaman|خبرة|अनुभव)",
        re.I,
    ),
    re.compile(rf"{_NUM}\s*年(?:以上)?(?:的)?(?:工作|相关)?(?:经验|経験|経歴)", re.I),
    re.compile(rf"(?:경력|工作经验|工作年限)\s*[:：]?\s*{_NUM}\s*년?年?", re.I),
    re.compile(rf"experience[^\n\d]{{0,30}}?{_NUM}\+?\s*(?:years?|yrs?)(?:\s*(?:and\s*)?(\d+)\s*months?)?", re.I),
    re.compile(rf"опыт\w*[^\n\d]{{0,30}}?{_NUM}\+?\s*(?:год\w*|лет)(?:\s*(\d+)\s*месяц\w*)?", re.I),
    re.compile(rf"{_NUM}\+?\s*(?:год\w*|лет)\s+опыт\w*", re.I),
]

_SEP = r"\s*[:：\-–—]\s*"
NAME_LABEL = re.compile(
    r"^\s*(?:full name|name|фио|ф\.и\.о\.|имя|піб|ім'я|аты-жөні|nombre(?: completo)?|nom complet|nom|"
    r"nome(?: completo)?|vor- und nachname|ad soyad|imię i nazwisko|ism|nama(?: lengkap)?|"
    r"姓名|氏名|名前|이름|성명|الاسم|नाम|аты-жөнү|ном(?: ва насаб)?|ad,? soyad|ady,? famili[ýy]asy|"
    r"نام(?: و نام خانوادگی)?|họ (?:và )?tên|naam|שם(?: מלא)?)" + _SEP + r"(.+)$",
    re.I | re.M,
)
# A Chinese, Japanese or Korean name on its own line ("王芳", "山田 太郎", "김민수").
CJK_NAME = re.compile(r"^(?:[\u4e00-\u9fff]{2,4}|[\u4e00-\u9fff]{1,3}\s[\u4e00-\u9fff]{1,3}|[\uac00-\ud7a3]{2,4})$")


# Lower-case parts of names: "van der Berg", "de la Cruz", "bin Rashid", "al-Khatib".
NAME_PARTICLES = {
    "van", "der", "den", "de", "del", "della", "la", "le", "von", "zu", "da", "di", "du", "dos", "das",
    "bin", "binti", "ibn", "al", "el", "ben", "y", "e",
    "qızı", "oğlu", "qizi", "ogli", "кызы", "уулу", "қызы", "ұлы",
}
_APOSTROPHES = "'’‘ʻʼ`"


def _is_name_word(word: str, first: bool = False) -> bool:
    """A word of a person's name: capitalised (Anna, O'Brien, McDonald, Jean-Luc, Qo'chqorov)
    or a particle like "van" or "bin" inside the name."""
    word = word.strip(",")
    if not first and word in NAME_PARTICLES:
        return True
    letters = word
    for mark in "-" + _APOSTROPHES:
        letters = letters.replace(mark, "")
    if len(letters) < 2 or not letters.isalpha() or not word[0].isupper():
        return False
    # Each part after a hyphen or apostrophe may start with a capital (O'Brien, Smith-Jones);
    # "Mc"/"Mac" may be followed by one (McDonald).
    for part in re.split(rf"[-{_APOSTROPHES}]", word):
        body = part[1:]
        if part[:2] in ("Mc",) or part[:3] == "Mac":
            body = part[3:] if part[:3] == "Mac" else part[2:]
            body = body[1:] if body[:1].isupper() else body
        if body and not body.islower():
            return False
    return True


def _is_caps_name_word(word: str) -> bool:
    """A name written in capitals, as in many CIS CVs: KARIMOVA, O'G'LI, ТОШМАТОВ."""
    letters = word.strip(",")
    for mark in "-" + _APOSTROPHES:
        letters = letters.replace(mark, "")
    return len(letters) >= 2 and letters.isalpha() and letters.isupper()


def _capitalise_name(line: str) -> str:
    """KARIMOVA DILNOZA O'G'LI -> Karimova Dilnoza O'g'li (str.title would give O'G'Li)."""
    def word(w: str) -> str:
        return "-".join(part[:1].upper() + part[1:].lower() for part in w.split("-"))
    return " ".join(word(w) for w in line.split())


# Titles of the document itself, never a person's name.
NOT_A_NAME = re.compile(
    r"resume|résumé|curriculum|vitae|\bcv\b|резюме|lebenslauf|ma['‘ʻ’]?lumotnoma|маълумотнома|объективка|"
    r"obyektivka|түйіндеме|özgeçmiş|ozgecmis|życiorys|currículo|السيرة الذاتية|简历|履歴書|이력서|"
    r"rezýume|t[əe]rc[üu]meyi-?hal|رزومه|sơ yếu lý lịch|lý lịch|קורות חיים",
    re.I,
)
POSITION_LABEL = re.compile(
    r"^\s*(?:desired position|target position|job title|position|objective|"
    r"желаемая должность(?: и зарплата)?|должность|позиция|бажана посада|посада|лауазым|lavozim|"
    r"puesto(?: deseado)?|cargo|poste(?: recherché)?|posizione|wunschposition|pozisyon|stanowisko|posisi|"
    r"求职意向|应聘职位|职位|希望職種|職種|희망 직무|지원 분야|المسمى الوظيفي|الوظيفة|पद)" + _SEP + r"(.+)$",
    re.I | re.M,
)
# Personal details: never read, and never taken for the job title.
PERSONAL = re.compile(
    r"^\s*(?:age|gender|sex|date of birth|born|birthday|nationality|citizenship|marital status|address|"
    r"возраст|пол|дата рождения|родил[ась]{1,2}|гражданство|семейное положение|адрес|вік|стать|"
    r"жасы|жынысы|yosh|jins|edad|sexo|nacionalidad|fecha de nacimiento|âge|sexe|nationalité|"
    r"alter|geschlecht|staatsangehörigkeit|geburtsdatum|idade|età|yaş|cinsiyet|uyruk|wiek|płeć|"
    r"usia|jenis kelamin|年龄|性别|出生|国籍|年齢|性別|나이|성별|العمر|الجنس|आयु|लिंग|"
    r"nationality|национальность|millati|миллати|ұлты|tug['‘’ʻ]ilgan|туғилган|туған|partiyaviyligi|партиявийлиги|"
    r"uyruğu|staatsangehörigkeit|nacionalidad|الجنسية|"
    r"туулган|жарандыгы|улуту|үй-бүлөлүк абалы|дареги|санаи таваллуд|миллат|шаҳрвандӣ|суроға|"
    r"doğum tarixi|vətəndaşlıq|ailə vəziyyəti|ünvan|doglan senesi|milleti|raýatlygy|maşgala ýagdaýy|"
    r"تاریخ تولد|وضعیت تاهل|جنسیت|ملیت|سن|آدرس|ngày sinh|giới tính|quốc tịch|tình trạng hôn nhân|địa chỉ|"
    r"geboortedatum|nationaliteit|geslacht|burgerlijke staat|adres|תאריך לידה|מצב משפחתי|גיל|מין|כתובת|אזרחות)\b",
    re.I,
)

# "Languages: English (B2), Russian" written on one line, without a heading.
LANGUAGE_LABEL = re.compile(
    r"^\s*(?:languages?|language skills|foreign languages|знание языков|владение языками|иностранные языки|языки|"
    r"знання мов|мови|тілдер|шет тілдері|qaysi chet tillarini biladi|chet tillari|tillar|"
    r"қайси чет тилларини билади|чет тиллари|idiomas|langues|sprachen|sprachkenntnisse|l[íi]nguas|lingue|"
    r"yabanc[ıi] dil(?:ler)?|diller|j[ęe]zyki(?: obce)?|bahasa|اللغات|भाषाएँ|语言能力|语言|語学|외국어|언어|"
    r"тилдер|забонҳо|dill[əe]r|زبان[\u200c ]?ها|ngoại ngữ|talen|שפות)"
    r"\s*[:：\-–—]\s*(.+)$",
    re.I | re.M,
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-zа-я]{2,}", re.I)
PHONE = re.compile(r"(?<![\w+(])(?:\+|\()?\d[\d\s()\-.]{7,}\d(?!\w)")
PHONE_WORDS = re.compile(
    r"phone|mobile|tel|тел|моб|whatsapp|telegram|viber|handy|téléphone|teléfono|telefone|cep|"
    r"هاتف|الهاتف|جوال|电话|手机|電話|携帯|전화|휴대폰|mobil|تلفن|موبایل|همراه|điện thoại|sđt|đt|"
    r"telefoon|mobiel|טלפון|נייד",
    re.I,
)
YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")


@dataclass
class ParsedCV:
    name: str = ""
    position: str = ""
    email: str = ""
    phone: str = ""
    experience: float = 0.0
    skills: list[str] = field(default_factory=list)
    languages: list[tuple[str, str | None]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # codes, translated in the app

    def as_row(self) -> dict:
        return {
            "name": self.name,
            "position": self.position,
            "email": self.email,
            "phone": self.phone,
            "experience": self.experience,
            "skills": ", ".join(self.skills),
            "languages": format_languages(self.languages),
            "notes": self.notes,
        }


# ------------------------------------------------------------------ helpers


def split_sections(text: str) -> dict[str, str]:
    """Group lines under known headings. Text before any heading is 'header'."""
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in text.split("\n"):
        kind = next((k for k, rx in _HEADING_RE.items() if rx.match(line)), None)
        if kind:
            current = kind
            sections.setdefault(kind, [])
        else:
            sections.setdefault(current, []).append(line)
    return {k: "\n".join(v) for k, v in sections.items()}


def _is_heading(line: str) -> bool:
    return any(rx.match(line) for rx in _HEADING_RE.values())


def find_email(text: str) -> str:
    m = EMAIL.search(text)
    return m.group(0).rstrip(".") if m else ""


def find_phone(text: str) -> str:
    """The first phone-like number that is not a date range."""
    for line in text.split("\n"):
        for m in PHONE.finditer(line):
            raw = m.group(0).strip()
            digits = re.sub(r"\D", "", raw)
            looks_like_phone = raw.startswith(("+", "(")) or PHONE_WORDS.search(line)
            # Local numbers without the country code have 9 digits in Uzbekistan and elsewhere.
            if not (10 if not looks_like_phone else 9) <= len(digits) <= 15:
                continue
            if not looks_like_phone and ("." in raw or len(YEAR.findall(raw)) >= 2):
                continue  # "03.2018 - 05.2021" and "2018 - 2022" are dates
            return " ".join(raw.split())
    return ""


def _looks_like_name(line: str, vocab: Vocabulary | None) -> str | None:
    """The name written on this line, or None."""
    if NOT_A_NAME.search(line) or _is_heading(line) or EMAIL.search(line) or re.search(r"[\d@/|()]", line):
        return None
    words = line.split()
    if not 2 <= len(words) <= 5:
        return CJK_NAME.match(line) and line or None
    if all(_is_name_word(w, first=(i == 0)) for i, w in enumerate(words)):
        name = line
    elif all(_is_caps_name_word(w) for w in words):
        name = _capitalise_name(line)
    else:
        return None
    # "Data Analysis", "Project Management", "English Russian": skills and languages, not people.
    if vocab is not None and _all_known_terms(line, vocab):
        return None
    return name


def _all_known_terms(line: str, vocab: Vocabulary) -> bool:
    found = [*vocab.find_skills(line), *(name for name, _ in vocab.find_languages(line))]
    covered = sum(len(term.split()) for term in found)
    return bool(found) and covered >= len(line.split())


def find_name(text: str, filename: str, vocab: Vocabulary | None = None) -> tuple[str, bool]:
    """Return (name, found_in_text)."""
    labelled = NAME_LABEL.search(text)
    if labelled:
        name = labelled.group(1).strip(" |")
        if all(_is_caps_name_word(w) for w in name.split()):
            name = _capitalise_name(name)
        return name, True

    lines = [line.strip(" |") for line in text.split("\n") if line.strip(" |")]
    for line in lines[:8]:
        name = _looks_like_name(line, vocab)
        if name:
            return name, True

    stem = re.sub(r"[_\-.]+", " ", Path(filename).stem)
    stem = NOT_A_NAME.sub(" ", stem)
    stem = re.sub(r"\d+", " ", stem)
    return " ".join(stem.split()).title() or Path(filename).stem, False


def find_position(text: str, sections: dict[str, str], name: str) -> str:
    """The job the person is looking for, if the CV says so."""
    labelled = POSITION_LABEL.search(text)
    if labelled:
        return labelled.group(1).strip()[:80]
    for line in sections.get("position", "").split("\n"):
        if line.strip():
            return line.strip()[:80]
    # Otherwise: a short line right after the name, e.g. "Data Analyst".
    lines = [line.strip(" |") for line in sections.get("header", "").split("\n") if line.strip(" |")]
    if name in lines:
        for line in lines[lines.index(name) + 1: lines.index(name) + 3]:
            if (
                len(line) <= 60
                and not EMAIL.search(line)
                and not find_phone(line)
                and not re.search(r"\d{3}", line)
                and not _is_heading(line)
                and not PERSONAL.search(line)
            ):
                return line
    return ""


def _month(token: str | None, default: int) -> int:
    if not token:
        return default
    token = token.lower().replace("i̇", "i").rstrip(".")
    if token.isdigit():
        return min(max(int(token), 1), 12)
    return MONTHS_FULL.get(token) or MONTHS.get(token[:3], default)


def _is_month_word(word: str) -> bool:
    word = word.lower().replace("i̇", "i").rstrip(".")
    return word in MONTHS_FULL or (len(word) >= 3 and word[:3] in MONTHS)


# "2019 y.", "2015 г.", "2017 ж.", "2014-2016 yy.", "2010-2013 йй." -> just the years.
_YEAR_SUFFIX = re.compile(
    r"((?:19|20)\d{2})\s*-?\s*(?:yy?|yil\w*|йй?|йил\w*|жж?|жыл\w*|гг?|года?|году|r|rok\w*|yıl\w*|ý|ýyl\w*|il)\.?(?=[\s,;:–—\-)]|$)",
    re.I,
)
# "2019 sentabr", "2017 қыркүйек" (year first, as in Uzbek and Kazakh) -> "sentabr 2019".
_YEAR_THEN_MONTH = re.compile(r"((?:19|20)\d{2})\s+([^\W\d_]{3,10}\.?)")
# "since 2020", "seit 04/2021", "Depuis janvier 2022", "с 2019": still working there.
_SINCE = re.compile(
    rf"(?:^|(?<=[\s(|:;,]))(?:since|from|seit|ab|depuis|desde|dal|dall['’]|od|с|з|бастап|dan|sinds|vanaf|từ|מאז|از|аз)"
    rf"\s+{_date('s')}"
    # ...but not "since 2019 to 2021": that is an ordinary range.
    rf"(?!\s*(?:{_RANGE_SEP})\s*(?:(?:[^\W\d_]{{3,10}}\.?|\d{{1,2}})[\s./-]*)?(?:19|20)\d{{2}})",
    re.I,
)


# Persian (Solar Hijri) months and how they line up with Western ones (approximately).
_PERSIAN_MONTHS = {
    "فروردین": 4, "اردیبهشت": 5, "خرداد": 6, "تیر": 7, "مرداد": 8, "شهریور": 9,
    "مهر": 10, "آبان": 11, "آذر": 12, "دی": 1, "بهمن": 2, "اسفند": 3,
}
_PERSIAN_LETTERS = re.compile(r"[پچژگکی]")


def _persian_calendar(text: str) -> str:
    """Iranian CVs count years from the Solar Hijri calendar: 1397 is 2018."""
    if not _PERSIAN_LETTERS.search(text):
        return text

    def month_year(m: re.Match) -> str:
        month, year = _PERSIAN_MONTHS[m.group(1)], int(m.group(2))
        return f"{month}/{year + (622 if month <= 3 else 621)}"

    months = "|".join(_PERSIAN_MONTHS)
    text = re.sub(rf"(?<!\w)({months})\s*(1[34]\d{{2}})(?!\d)", month_year, text)
    return re.sub(r"(?<!\d)(1[34]\d{2})(?!\d)", lambda m: str(int(m.group(1)) + 621), text)


def _prepare_dates(text: str) -> str:
    """Rewrite dates written in local ways into the forms DATE_RANGE understands."""
    text = _persian_calendar(normalise(text))
    # "Tháng 6/2016", "tháng 6 năm 2016" (Vietnamese) -> "6/2016"
    text = re.sub(r"tháng\s*(\d{1,2})\s*(?:/|năm)\s*((?:19|20)\d{2})", r"\1/\2", text, flags=re.I)
    # "2018年3月" (Chinese, Japanese) and "2018년 3월" (Korean) -> "3.2018"
    text = re.sub(r"((?:19|20)\d{2})\s*[年년]\s*(\d{1,2})\s*[月월]", r"\2.\1", text)
    text = re.sub(r"((?:19|20)\d{2})\s*[年년]", r"\1", text)
    text = _YEAR_SUFFIX.sub(r"\1", text)
    # "marzo de 2023", "janeiro de 2020" -> "marzo 2023"
    text = re.sub(
        r"([^\W\d_]{3,10})\s+(?:de|del|di)\s+((?:19|20)\d{2})",
        lambda m: f"{m.group(1)} {m.group(2)}" if _is_month_word(m.group(1)) else m.group(0), text, flags=re.I,
    )
    text = _YEAR_THEN_MONTH.sub(
        lambda m: f"{m.group(2)} {m.group(1)}" if _is_month_word(m.group(2)) else m.group(0), text
    )
    # Abbreviations of "until now": h.v. (hozirgi vaqtgacha), ҳ.в., н.в.
    return re.sub(r"(?<!\w)(?:h|ҳ|х)\.\s?v\.?|(?<!\w)ҳ\.\s?в\.?", "present", text, flags=re.I)


def experience_from_dates(text: str, today: date | None = None) -> float | None:
    """Add up job date ranges, counting overlaps once. None if there are none."""
    today = today or date.today()
    text = _prepare_dates(text)
    intervals = []
    for m in _SINCE.finditer(text):
        start = int(m.group("sy")) * 12 + _month(m.group("sm"), 1) - 1
        if start < today.year * 12 + today.month:
            intervals.append((start, today.year * 12 + today.month))
    for m in DATE_RANGE.finditer(text):
        sy = int(m.group("sy"))
        sm = _month(m.group("sm"), 1)
        start = sy * 12 + sm - 1  # months counted from year 0; the end is exclusive
        if m.group("present"):
            ey, end = today.year, today.year * 12 + today.month
        else:
            ey = int(m.group("ey"))
            if m.group("em"):
                end = ey * 12 + _month(m.group("em"), 12)  # the end month counts fully
            else:
                end = ey * 12 + (12 if ey == sy else 0)  # "2015 - 2019": 4 years
        if end < start or ey > today.year + 1:
            continue
        intervals.append((start, max(end, start + 1)))

    if not intervals:
        return None
    intervals.sort()
    total, (cur_start, cur_end) = 0, intervals[0]
    for start, end in intervals[1:]:
        if start <= cur_end:
            cur_end = max(cur_end, end)
        else:
            total += cur_end - cur_start
            cur_start, cur_end = start, end
    total += cur_end - cur_start
    return round(total / 12, 1)


def language_text(text: str, sections: dict[str, str]) -> str:
    """Where to look for languages: the Languages section, else "Languages: ..." lines,
    else the whole CV without personal details ("Nationality: Russian" is not a language)."""
    if sections.get("languages", "").strip():
        return sections["languages"]
    labelled = [m.group(1) for m in LANGUAGE_LABEL.finditer(text)]
    if labelled:
        return "\n".join(labelled)
    return "\n".join(line for line in text.split("\n") if not PERSONAL.search(line))


def find_experience(text: str, sections: dict[str, str], today: date | None = None) -> tuple[float, str]:
    """Return (years, how): 'stated', 'dates' or 'not_found'."""
    for pattern in STATED_EXPERIENCE:
        m = pattern.search(text)
        if m:
            years = float(m.group(1).replace(",", "."))
            months = m.group(2) if m.lastindex and m.lastindex >= 2 else None
            if months:
                years += int(months) / 12
            return round(years, 1), "stated"

    if "experience" in sections:
        scope = sections["experience"]
    else:
        # Without an experience heading, at least keep study years out.
        scope = "\n".join(v for k, v in sections.items() if k != "education")
    years = experience_from_dates(scope, today)
    if years is not None:
        return years, "dates"
    return 0.0, "not_found"


# ------------------------------------------------------------------ main


# Persian (۱۲۳) and Arabic-Indic (١٢٣) digits are read as 123.
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def parse_cv(text: str, filename: str, vocab: Vocabulary, today: date | None = None) -> ParsedCV:
    text = text.translate(_DIGITS)
    sections = split_sections(text)
    name, name_found = find_name(text, filename, vocab)
    years, how = find_experience(text, sections, today)
    skills = vocab.find_skills(text)
    languages = vocab.find_languages(language_text(text, sections))

    cv = ParsedCV(
        name=name,
        position=find_position(text, sections, name),
        email=find_email(text),
        phone=find_phone(text),
        experience=years,
        skills=skills,
        languages=languages,
    )
    if not name_found:
        cv.notes.append("name_from_file")
    if how == "dates":
        cv.notes.append("experience_from_dates")
    elif how == "not_found":
        cv.notes.append("experience_not_found")
    if not skills:
        cv.notes.append("no_skills")
    if not languages:
        cv.notes.append("no_languages")
    if not cv.email and not cv.phone:
        cv.notes.append("no_contacts")
    return cv


def parse_cv_file(filename: str, content: bytes, vocab: Vocabulary, today: date | None = None) -> tuple[ParsedCV, str]:
    """Read a CV file. Returns (parsed fields, full text). Raises UnreadableFile."""
    text, by_ocr = extract(filename, content)
    cv = parse_cv(text, filename, vocab, today)
    if by_ocr:
        cv.notes.insert(0, "read_by_ocr")  # letters may be misread: HR should look at the details
    return cv, text
