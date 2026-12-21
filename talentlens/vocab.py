"""Skill and language dictionary shared by CV reading, job reading and matching.

Each skill has one canonical name and several patterns (regular expressions,
case-insensitive, matched as whole words). "MS Excel" and "Excel" in a CV
both become "Excel", so both sides of a match use the same names.

Language names are recognised in many languages ("Inglés", "Englisch",
"英语", "ағылшын тілі" all mean English), using the names from Babel (Unicode
CLDR data). Skills have synonyms in the main world languages; HR can add
their own skills and synonyms in any language in the app.
Texts are compared with "ё" written as "е".
"""
from __future__ import annotations

import re
from functools import lru_cache

from babel import Locale

SKILLS: dict[str, list[str]] = {
    # ---- data and analytics
    "Python": [r"python\d?"],
    "SQL": [r"sql", r"t-sql", r"pl/sql", r"postgres(?:ql)?", r"mysql", r"ms sql(?: server)?", r"clickhouse"],
    "Excel": [r"(?:ms |microsoft )?excel"],
    "Google Sheets": [r"google sheets", r"google таблиц\w*"],
    "Power BI": [r"power ?bi"],
    "Tableau": [r"tableau"],
    "Looker Studio": [r"looker(?: studio)?", r"data studio"],
    "Data Analysis": [r"data analy(?:sis|tics)", r"анализ\w* данных", r"аналитик\w* данных"],
    "Data Visualization": [r"data visuali[sz]ation", r"визуализаци\w* данных"],
    "Statistics": [r"statistics", r"статистик\w*"],
    "A/B Testing": [r"a/b[- ]?test\w*", r"ab[- ]test\w*", r"a/b[- ]?тест\w*", r"аб[- ]тест\w*"],
    "Machine Learning": [r"machine learning", r"машинн\w* обучени\w*", r"ml"],
    "Pandas": [r"pandas"],
    "ETL": [r"etl"],
    "Spark": [r"apache spark", r"pyspark", r"spark"],
    "Airflow": [r"airflow"],
    # ---- software development
    "JavaScript": [r"javascript", r"js"],
    "TypeScript": [r"typescript"],
    "React": [r"react(?:\.?js)?"],
    "Vue.js": [r"vue(?:\.?js)?"],
    "Angular": [r"angular(?:js)?"],
    "Node.js": [r"node\.?js"],
    "HTML": [r"html5?"],
    "CSS": [r"css3?"],
    "Java": [r"java"],
    "Kotlin": [r"kotlin"],
    "Swift": [r"swift(?:ui)?"],
    "C#": [r"c#", r"\.net"],
    "C++": [r"c\+\+"],
    "Go": [r"golang"],
    "PHP": [r"php"],
    "Django": [r"django"],
    "Flask": [r"flask"],
    "FastAPI": [r"fastapi"],
    "REST API": [r"rest(?:ful)? api", r"restful"],
    "Git": [r"git", r"github", r"gitlab"],
    "Docker": [r"docker"],
    "Kubernetes": [r"kubernetes", r"k8s"],
    "Linux": [r"linux", r"unix"],
    "CI/CD": [r"ci/cd", r"ci-cd"],
    "AWS": [r"aws", r"amazon web services"],
    "Azure": [r"azure"],
    "QA Testing": [r"qa", r"manual testing", r"software testing", r"ручн\w* тестировани\w*", r"тестировани\w* по"],
    "Selenium": [r"selenium"],
    "1C": [r"1[cс](?:[: ]предприятие)?"],
    "SAP": [r"sap"],
    # ---- design
    "Figma": [r"figma"],
    "Photoshop": [r"(?:adobe )?photoshop", r"фотошоп\w*"],
    "Illustrator": [r"(?:adobe )?illustrator"],
    "UX/UI Design": [r"ux/ui", r"ui/ux", r"ux design", r"ui design", r"ux[- ]дизайн\w*", r"ui[- ]дизайн\w*"],
    # ---- management
    "Project Management": [r"project management", r"управлени\w* проект\w*"],
    "Product Management": [r"product management", r"product owner", r"управлени\w* продукт\w*"],
    "Agile": [r"agile"],
    "Scrum": [r"scrum"],
    "Kanban": [r"kanban", r"канбан"],
    "Jira": [r"jira"],
    "Confluence": [r"confluence"],
    "Business Analysis": [r"business analysis", r"бизнес[- ]анализ\w*"],
    "Budgeting": [r"budgeting", r"бюджетировани\w*"],
    "Team Management": [r"team management", r"people management", r"управлени\w* команд\w*", r"руководств\w* команд\w*", r"управлени\w* персонал\w*"],
    "Leadership": [r"leadership", r"team lead\w*", r"лидерск\w*", r"лидерств\w*"],
    # ---- soft skills
    "Communication": [r"communication", r"коммуникаци\w*", r"коммуникабельн\w*"],
    "Teamwork": [r"teamwork", r"team player", r"командн\w* работ\w*"],
    "Negotiation": [r"negotiation\w*", r"переговор\w*"],
    "Presentation Skills": [r"presentation\w*", r"презентаци\w*", r"публичн\w* выступлени\w*"],
    "Time Management": [r"time management", r"тайм[- ]менеджмент\w*"],
    # ---- HR
    "Recruitment": [r"recruit(?:ment|ing)", r"talent acquisition", r"sourcing", r"рекрутинг\w*", r"подбор\w* персонал\w*", r"поиск\w* и подбор\w*"],
    "HR Analytics": [r"hr analytics", r"people analytics", r"hr[- ]аналитик\w*"],
    "Interviewing": [r"interviewing", r"conducting interviews", r"проведени\w* собеседовани\w*", r"проведени\w* интервью"],
    "Onboarding": [r"onboarding", r"онбординг\w*", r"адаптаци\w* персонал\w*", r"адаптаци\w* сотрудник\w*"],
    "HR Administration": [r"hr administration", r"personnel records", r"кадров\w* делопроизводств\w*", r"кадров\w* учет\w*", r"кадров\w* документ\w*"],
    "Labour Law": [r"labou?r law", r"employment law", r"трудов\w* законодательств\w*", r"трудов\w* кодекс\w*", r"трудово\w* прав\w*", r"тк рф"],
    "Compensation & Benefits": [r"c&b", r"compensation (?:and|&) benefits", r"компенсаци\w* и льгот\w*"],
    "Payroll": [r"payroll", r"расч[её]т\w* (?:заработн\w* плат\w*|зарплат\w*)", r"начислени\w* (?:заработн\w* плат\w*|зарплат\w*)"],
    "Training & Development": [r"training (?:and|&) development", r"l&d", r"обучени\w* (?:и развити\w* )?персонал\w*"],
    "Employer Branding": [r"employer brand\w*", r"hr[- ]бренд\w*", r"бренд\w* работодател\w*"],
    "Performance Management": [r"performance management", r"performance review\w*", r"оценк\w* персонал\w*"],
    # ---- sales and customers
    "Sales": [r"sales", r"продаж\w*"],
    "B2B Sales": [r"b2b"],
    "CRM": [r"crm", r"amocrm", r"битрикс ?24", r"bitrix ?24"],
    "Salesforce": [r"salesforce"],
    "Cold Calling": [r"cold call\w*", r"холодн\w* звонк\w*"],
    "Account Management": [r"account management", r"key account\w*", r"ведени\w* клиент\w*", r"работ\w* с ключев\w* клиент\w*"],
    "Customer Service": [r"customer service", r"customer support", r"клиентск\w* сервис\w*", r"обслуживани\w* клиент\w*"],
    # ---- marketing
    "Marketing": [r"marketing", r"маркетинг\w*"],
    "Digital Marketing": [r"digital[- ]marketing", r"digital[- ]маркетинг\w*", r"интернет[- ]маркетинг\w*"],
    "SEO": [r"seo"],
    "SMM": [r"smm"],
    "Contextual Advertising": [r"ppc", r"google ads", r"яндекс\.? ?директ\w*", r"контекстн\w* реклам\w*"],
    "Google Analytics": [r"google analytics"],
    "Yandex Metrica": [r"яндекс\.? ?метрик\w*", r"yandex\.? ?metri[ck]a"],
    "Copywriting": [r"copywriting", r"копирайтинг\w*"],
    "Content Marketing": [r"content marketing", r"контент[- ]маркетинг\w*"],
    "Email Marketing": [r"e-?mail marketing", r"email[- ]маркетинг\w*", r"email[- ]рассылк\w*"],
    # ---- finance
    "Accounting": [r"accounting", r"бухгалтерск\w* учет\w*", r"бухучет\w*"],
    "Financial Analysis": [r"financial analysis", r"финансов\w* анализ\w*"],
    "Financial Modelling": [r"financial model\w*", r"финансов\w* моделировани\w*", r"финансов\w* модел\w*"],
    "IFRS": [r"ifrs", r"мсфо"],
    "Taxation": [r"taxation", r"tax accounting", r"налогов\w* учет\w*", r"налогообложени\w*"],
    "Audit": [r"audit\w*", r"аудит\w*"],
    # ---- operations
    "Logistics": [r"logistics", r"логистик\w*"],
    "Supply Chain": [r"supply chain", r"цеп\w* поставок"],
    "Procurement": [r"procurement", r"purchasing", r"закуп\w*"],
    "Warehouse Management": [r"warehouse\w*", r"складск\w*"],
    # ---- office and other
    "MS Office": [r"ms office", r"microsoft office"],
    "Word": [r"ms word", r"microsoft word"],
    "PowerPoint": [r"power ?point"],
    "Driving Licence": [r"driver'?s licen[cs]e", r"driving licen[cs]e", r"водительск\w* прав\w*", r"прав\w* категори\w* [bвс]"],
}

# Synonyms of common skills in other languages (es, fr, de, pt, it, tr, pl,
# uk, kk, uz, id, zh, ja, ko, ar, hi). Technical names (Python, Excel...)
# are the same everywhere and need no translation.
SKILL_SYNONYMS: dict[str, list[str]] = {
    "Data Analysis": [r"an[áa]lisis de datos", r"analyse de donn[ée]es", r"datenanalyse", r"an[áa]lise de dados",
                      r"analisi (?:dei )?dati", r"veri analizi", r"analiz\w* danych", r"аналіз\w* даних",
                      r"деректерді талдау", r"ma['‘ʻ]lumotlar tahlili", r"analisis data", "数据分析", "データ分析",
                      "데이터 분석", "تحليل البيانات", "डेटा विश्लेषण"],
    "Statistics": [r"estad[íi]stica", r"statistique\w*", r"statistik", r"estat[íi]stica", r"statistica",
                   r"istatistik", r"statystyk\w*", r"статистик\w*", "统计", "統計", "통계", "إحصاء", "सांख्यिकी"],
    "Machine Learning": [r"aprendizaje autom[áa]tico", r"apprentissage automatique", r"maschinelles lernen",
                         r"aprendizado de m[áa]quina", r"apprendimento automatico", r"makine [öo]ğrenmesi",
                         r"uczeni\w* maszynow\w*", r"машинн\w* навчанн\w*", "机器学习", "機械学習", "머신러닝"],
    "Project Management": [r"gesti[óo]n de proyectos", r"gestion de projets?", r"projektmanagement",
                           r"gest[ãa]o de projetos", r"gestione (?:dei |di )?progett\w*", r"proje y[öo]netimi",
                           r"zarz[ąa]dzani\w* projekt\w*", r"управлінн\w* проект\w*", r"жобаларды басқару",
                           r"loyiha\w* boshqaruv\w*", r"manajemen proyek", "项目管理", "プロジェクト管理",
                           "프로젝트 관리", "إدارة المشاريع", "परियोजना प्रबंधन"],
    "Team Management": [r"gesti[óo]n de equipos?", r"gestion d['’][ée]quipe", r"f[üu]hrung\w*", r"gest[ãa]o de equipes?",
                        r"gestione (?:del )?team", r"ekip y[öo]netimi", r"zarz[ąa]dzani\w* zesp\w*",
                        r"управлінн\w* команд\w*", "团队管理", "チームマネジメント", "팀 관리", "إدارة الفريق"],
    "Leadership": [r"liderazgo", r"lideran[çc]a", r"liderlik", r"przyw[óo]dztw\w*", r"лідерств\w*",
                   r"көшбасшылық", r"yetakchilik", r"kepemimpinan", "领导力", "リーダーシップ", "리더십", "القيادة", "नेतृत्व"],
    "Communication": [r"comunicaci[óo]n", r"kommunikation\w*", r"comunica[çc][ãa]o", r"comunicazione",
                      r"ileti[şs]im", r"komunikac\w*", r"комунікаці\w*", r"комуніка\w*", r"коммуникация",
                      r"muloqot", r"komunikasi", "沟通", "コミュニケーション", "커뮤니케이션", "التواصل", "संवाद"],
    "Teamwork": [r"trabajo en equipo", r"travail d['’][ée]quipe", r"teamarbeit", r"teamf[äa]hig\w*",
                 r"trabalho em equipe", r"lavoro di squadra", r"tak[ıi]m [çc]al[ıi][şs]mas[ıi]", r"prac\w* zespo\w*",
                 r"командн\w* робот\w*", r"jamoa\w* ishla\w*", r"kerja sama tim", "团队合作", "チームワーク", "팀워크"],
    "Negotiation": [r"negociaci[óo]n", r"n[ée]gociation", r"verhandlung\w*", r"negocia[çc][ãa]o", r"negoziazione",
                    r"m[üu]zakere", r"negocjac\w*", r"переговор\w*", r"muzokara\w*", r"negosiasi", "谈判", "交渉", "협상", "التفاوض"],
    "Presentation Skills": [r"presentaciones", r"pr[ée]sentation\w*", r"pr[äa]sentation\w*", r"apresenta[çc][õo]es",
                            r"presentazion\w*", r"sunum", r"prezentac\w*", r"презентаці\w*", "演讲", "プレゼンテーション", "프레젠테이션"],
    "Time Management": [r"gesti[óo]n del tiempo", r"gestion du temps", r"zeitmanagement", r"gest[ãa]o do tempo",
                        r"zaman y[öo]netimi", r"тайм[- ]менеджмент", "时间管理", "タイムマネジメント", "시간 관리"],
    "Recruitment": [r"reclutamiento", r"selecci[óo]n de personal", r"recrutement", r"personalbeschaffung",
                    r"recruiting", r"recrutamento", r"recrutamento e sele[çc][ãa]o", r"reclutamento",
                    r"selezione del personale", r"i[şs]e al[ıi]m", r"rekrutac\w*", r"рекрутинг\w*", r"підбір\w* персонал\w*",
                    r"персоналды іріктеу", r"xodim\w* tanla\w*", r"rekrutmen", "招聘", "採用", "채용", "التوظيف", "भर्ती"],
    "Interviewing": [r"entrevistas", r"conducci[óo]n de entrevistas", r"entretiens? d['’]embauche", r"vorstellungsgespr[äa]ch\w*",
                     r"m[üu]lakat", r"rozmow\w* rekrutac\w*", r"співбесід\w*", r"suhbat\w*", r"wawancara", "面试", "面接", "면접"],
    "Onboarding": [r"incorporaci[óo]n", r"int[ée]gration des nouveaux", r"einarbeitung", r"integra[çc][ãa]o de novos",
                   r"oryantasyon", r"адаптаці\w* персонал\w*", "入职", "オンボーディング", "온보딩"],
    "HR Administration": [r"administraci[óo]n de personal", r"administration du personnel", r"personalverwaltung",
                          r"departamento pessoal", r"amministrazione del personale", r"personel i[şs]leri",
                          r"kadr\w*", r"кадров\w* діловодств\w*", r"кадрлық іс жүргізу", r"kadrlar bilan ishlash",
                          "人事管理", "労務管理", "인사 관리", "شؤون الموظفين"],
    "Labour Law": [r"derecho laboral", r"legislaci[óo]n laboral", r"droit du travail", r"arbeitsrecht",
                   r"legisla[çc][ãa]o trabalhista", r"diritto del lavoro", r"i[şs] hukuku", r"prawo pracy",
                   r"трудов\w* законодавств\w*", r"еңбек кодекс\w*", r"еңбек құқығ\w*", r"еңбек заңнама\w*",
                   r"mehnat kodeksi", r"mehnat qonunchilig\w*", r"меҳнат кодекс\w*", r"меҳнат қонунчилиг\w*",
                   "劳动法", "労働法", "노동법", "قانون العمل"],
    "Payroll": [r"ish haqi(?:ni)? hisobla\w*", r"иш ҳақи(?:ни)? ҳисобла\w*", r"жалақы(?:ны)? есепте\w*", r"bordro\w*",
                r"n[óo]mina\w*", r"paie", r"lohnabrechnung", r"entgeltabrechnung", r"lohnbuchhaltung",
                r"folha de pagamento", r"elaborazione (?:delle )?paghe", r"buste paga", r"kadry i p[łl]ace", r"lista p[łl]ac",
                r"нарахуванн\w* заробітн\w* плат\w*", r"penggajian", "الرواتب", "工资核算", "薪资核算", "薪酬核算",
                "給与計算", "급여 관리"],
    "Training & Development": [r"formaci[óo]n y desarrollo", r"formation et d[ée]veloppement", r"personalentwicklung",
                               r"treinamento e desenvolvimento", r"e[ğg]itim ve geli[şs]im", r"навчанн\w* персонал\w*", "培训", "研修"],
    "Sales": [r"ventas", r"vente\w*", r"vertrieb\w*", r"verkauf\w*", r"vendas", r"vendite", r"sat[ıi][şs]",
              r"sprzeda[żz]\w*", r"продаж\w*", r"сату", r"sotuv\w*", r"penjualan", "销售", "営業", "販売", "영업", "مبيعات", "बिक्री"],
    "Customer Service": [r"atenci[óo]n al cliente", r"servicio al cliente", r"service client\w*", r"kundenservice",
                         r"kundenbetreuung", r"atendimento ao cliente", r"servizio clienti", r"m[üu][şs]teri hizmetleri",
                         r"obs[łl]ug\w* klient\w*", r"обслуговуванн\w* клієнт\w*", r"mijozlarga xizmat", r"layanan pelanggan",
                         "客户服务", "客服", "カスタマーサービス", "고객 서비스", "خدمة العملاء", "ग्राहक सेवा"],
    "Account Management": [r"gesti[óo]n de cuentas", r"gestion de comptes", r"kundenmanagement", r"gest[ãa]o de contas",
                           r"key account", "客户管理", "大客户"],
    "Marketing": [r"mercadotecnia", r"pazarlama", r"маркетинг\w*", r"pemasaran", "市场营销", "营销", "マーケティング", "마케팅", "تسويق", "विपणन"],
    "Digital Marketing": [r"marketing digital", r"dijital pazarlama", r"marketing cyfrowy", r"цифров\w* маркетинг\w*",
                          "数字营销", "デジタルマーケティング", "디지털 마케팅", "التسويق الرقمي"],
    "Copywriting": [r"redacci[óo]n publicitaria", r"r[ée]daction", r"texterstellung", r"redator\w*", r"metin yazarl[ıi][ğg][ıi]",
                    r"копірайтинг\w*", "文案", "コピーライティング", "카피라이팅"],
    "Accounting": [r"contabilidad", r"comptabilit[ée]", r"buchhaltung", r"rechnungswesen", r"contabilidade", r"contabilit[àa]",
                   r"muhasebe", r"ksi[ęe]gowo[śs][ćc]", r"бухгалтерськ\w* облік\w*", r"бухгалтерлік есеп", r"buxgalteriya",
                   r"бухгалтерия ҳисоб\w*",
                   r"akuntansi", "会计", "会計", "経理", "회계", "محاسبة", "लेखांकन"],
    "Financial Analysis": [r"an[áa]lisis financiero", r"analyse financi[èe]re", r"finanzanalyse", r"an[áa]lise financeira",
                           r"analisi finanziaria", r"finansal analiz", r"analiz\w* finansow\w*", r"фінансов\w* аналіз\w*",
                           "财务分析", "財務分析", "재무 분석", "التحليل المالي"],
    "Budgeting": [r"presupuest\w*", r"budg[ée]tisation", r"budgetierung", r"or[çc]amento", r"b[üu]t[çc]e", r"бюджетуванн\w*", "预算", "予算"],
    "Audit": [r"auditor[íi]a", r"denetim", r"аудит\w*", "审计", "監査", "감사"],
    "Taxation": [r"impuestos", r"fiscalit[ée]", r"steuer\w*", r"tributa[çc][ãa]o", r"vergi", r"podatk\w*", r"оподаткуванн\w*",
                 r"soliq\w*", r"солиқ\w*", r"салық\w*", "税务", "税務"],
    "Logistics": [r"log[íi]stica", r"logistique", r"logistik", r"lojistik", r"logistyk\w*", r"логістик\w*", r"logistika",
                  "物流", "ロジスティクス", "물류", "الخدمات اللوجستية", "रसद"],
    "Supply Chain": [r"cadena de suministro", r"cha[îi]ne d['’]approvisionnement", r"lieferkette", r"cadeia de suprimentos",
                     r"tedarik zinciri", r"ланцюг\w* постачан\w*", "供应链", "サプライチェーン", "공급망", "سلسلة التوريد"],
    "Procurement": [r"compras", r"achats?", r"einkauf", r"beschaffung", r"acquisti", r"sat[ıi]n alma", r"zakup\w*",
                    r"закупівл\w*", r"xarid\w*", r"pengadaan", "采购", "購買", "調達", "구매", "المشتريات"],
    "Warehouse Management": [r"almac[ée]n\w*", r"entrep[ôo]t\w*", r"lager\w*", r"armaz[ée]m", r"magazzino", r"depo",
                             r"magazyn\w*", r"склад\w*", r"ombor\w*", r"gudang", "仓库", "倉庫", "창고", "مستودع"],
    "Driving Licence": [r"licencia de conducir", r"carn[ée]t? de conducir", r"permis de conduire", r"f[üu]hrerschein",
                        r"carteira de motorista", r"cnh", r"patente di guida", r"s[üu]r[üu]c[üu] belgesi", r"ehliyet",
                        r"prawo jazdy", r"посвідченн\w* водія", r"жүргізуші куәлігі", r"haydovchilik guvohnomasi",
                        r"sim [abc]", "驾照", "運転免許", "운전면허", "رخصة قيادة", "ड्राइविंग लाइसेंस"],
}
for _skill, _extra in SKILL_SYNONYMS.items():
    SKILLS[_skill] = SKILLS[_skill] + _extra

# Design and engineering software, common in CVs of engineers and architects.
SKILLS.update({
    "AutoCAD": [r"auto ?cad"],
    "Revit": [r"revit"],
    "ArchiCAD": [r"archi ?cad"],
    "SolidWorks": [r"solid ?works"],
    "3ds Max": [r"3ds ?max", r"3d ?max"],
})

# The same common skills in Kyrgyz, Tajik, Azerbaijani, Turkmen, Persian,
# Vietnamese, Dutch and Hebrew.
SKILL_SYNONYMS_2: dict[str, list[str]] = {
    "Data Analysis": [r"маалыматтарды талдоо", r"таҳлили маълумот\w*", r"m[əe]lumatlar[ıi]n t[əe]hlili",
                      r"maglumatlary seljer\w*", r"تحلیل داده\S*", r"phân tích dữ liệu", r"data[- ]?analyse",
                      r"ניתוח נתונים"],
    "Statistics": [r"آمار", r"thống kê", r"statistiek", r"סטטיסטיקה"],
    "Accounting": [r"бухгалтер\w* эсеп\w*", r"муҳосиб\w*", r"баҳисобгирии бухгалтерӣ", r"mühasibat\w*",
                   r"buhgalter\w* hasab\w*", r"حسابداری", r"kế toán", r"boekhouding", r"הנהלת חשבונות", r"חשבונאות"],
    "Taxation": [r"салык\w*", r"андоз\w*", r"vergi\w*", r"salgyt\w*", r"مالیات\S*", r"thuế", r"belasting\w*",
                 r"fiscaliteit", r"מיסוי"],
    "Audit": [r"حسابرسی", r"kiểm toán"],
    "Financial Analysis": [r"maliyy[əe] t[əe]hlili", r"تحلیل مالی", r"phân tích tài chính", r"financi[ëe]le analyse",
                           r"ניתוח פיננסי"],
    "Budgeting": [r"büdc[əe]\w*", r"بودجه[\u200c ]?بندی", r"lập ngân sách", r"budgettering", r"תקצוב"],
    "Payroll": [r"эмгек акы\w* эсепт\w*", r"ҳисоб\w* музди меҳнат", r"[əe]m[əe]k haqq[ıi]\w* hesabla\w*",
                r"zähmet haky\w* hasapla\w*", r"حقوق و دستمزد", r"tính lương", r"salarisadministratie",
                r"loonadministratie", r"חישוב שכר"],
    "Recruitment": [r"кадр\w* тандоо", r"интихоби кадр\w*", r"ҷалби кадр\w*", r"i[şs][əe] q[əe]bul", r"kadr seçimi",
                    r"işe almak", r"işgär saýla\w*", r"جذب و استخدام", r"جذب نیرو", r"tuyển dụng",
                    r"werving(?: en selectie)?", r"גיוס(?: עובדים)?"],
    "Labour Law": [r"эмгек мыйзам\w*", r"эмгек кодекс\w*", r"қонунгузории меҳнат\w*", r"кодекси меҳнат",
                   r"[əe]m[əe]k qanunvericiliyi", r"[əe]m[əe]k h[üu]ququ", r"[əe]m[əe]k m[əe]c[əe]ll[əe]si",
                   r"zähmet kanunçylyg\w*", r"zähmet kodeksi", r"قانون کار", r"luật lao động", r"arbeidsrecht",
                   r"דיני עבודה"],
    "HR Administration": [r"kadr işi", r"امور اداری پرسنل", r"hành chính nhân sự", r"personeelsadministratie"],
    "Negotiation": [r"сүйлөшүү\w*", r"гуфтушунид\w*", r"dan[ıi]ş[ıi]q\w*", r"gepleşik\w*", r"مذاکره", r"đàm phán",
                    r"onderhandel\w*", r"משא ומתן"],
    "Project Management": [r"долбоор\w* башкаруу", r"идоракунии лоиҳа\w*", r"layih[əe]\w* idar[əe]\w*",
                           r"taslama\w* dolandyr\w*", r"مدیریت پروژه", r"quản lý dự án", r"projectmanagement",
                           r"projectleiding", r"ניהול פרויקטים"],
    "Team Management": [r"команда\w* башкаруу", r"komanda\w* idar[əe]\w*", r"مدیریت تیم", r"quản lý nhóm",
                        r"teamleiding", r"leidinggeven", r"ניהול צוות"],
    "Teamwork": [r"командада иштөө", r"komanda işi", r"کار تیمی", r"làm việc nhóm", r"samenwerken", r"עבודת צוות"],
    "Sales": [r"сатуу", r"фурӯш", r"satuw\w*", r"فروش", r"bán hàng", r"verkoop", r"מכירות"],
    "Customer Service": [r"кардарларды тейлөө", r"хизматрасонӣ ба мизоҷон", r"müşt[əe]ri xidm[əe]ti",
                         r"müşt[əe]ril[əe]r[əe] xidm[əe]t", r"müşderi hyzmat\w*", r"خدمات مشتری", r"پشتیبانی مشتری",
                         r"chăm sóc khách hàng", r"dịch vụ khách hàng", r"klantenservice", r"klantcontact",
                         r"שירות לקוחות"],
    "Marketing": [r"marketinq", r"بازاریابی", r"tiếp thị", r"שיווק"],
    "Logistics": [r"لجستیک", r"hậu cần", r"logistiek", r"לוגיסטיקה"],
    "Procurement": [r"تدارکات", r"mua hàng", r"inkoop", r"רכש"],
    "Excel": [r"اکسل", r"אקסל"],
    "Driving Licence": [r"айдоочулук күбөлүк\w*", r"шаҳодатномаи ронандагӣ", r"sürücülük v[əe]siq[əe]si",
                        r"sürüjilik şahadatnamasy", r"گواهینامه رانندگی", r"bằng lái xe", r"rijbewijs",
                        r"רישיון נהיגה"],
}


def _persian_letters(pattern: str) -> str:
    """Iranian texts are often typed with the Arabic forms of ی and ک."""
    return pattern.replace("ی", "[یي]").replace("ک", "[کك]")


for _skill, _extra in SKILL_SYNONYMS_2.items():
    SKILLS[_skill] = SKILLS[_skill] + [_persian_letters(x) for x in _extra]

# Skills of many more trades and professions: healthcare, teaching, hotels and
# restaurants, shops, building and factories, law, office work, design, more IT.
# Each with its usual names in the main languages of the interface.
MORE_SKILLS: dict[str, list[str]] = {
    # ---- more IT
    "R": [r"r programming", r"r ?studio", r"r language", r"язык\w* r", r"(?:(?<=[,;/|•·(:])|(?<=[,;/|•·(:] ))r(?= ?(?:[,;/|•·)\n]|$))"],
    "Rust": [r"rust(?:lang)?"],
    "Ruby": [r"ruby(?: on rails)?"],
    "Scala": [r"scala"],
    "Android": [r"android"],
    "iOS": [r"ios"],
    "Flutter": [r"flutter"],
    "React Native": [r"react native"],
    "Laravel": [r"laravel"],
    "Spring": [r"spring (?:boot|framework|mvc|cloud)"],
    "MongoDB": [r"mongo ?db", r"mongo"],
    "Redis": [r"redis"],
    "Kafka": [r"(?:apache )?kafka"],
    "Elasticsearch": [r"elastic ?search", r"elk(?: stack)?"],
    "Oracle": [r"oracle(?: db| database| ebs| erp| apex)?", r"pl/sql"],
    "Terraform": [r"terraform"],
    "Ansible": [r"ansible"],
    "Google Cloud": [r"google cloud(?: platform)?", r"gcp"],
    "TensorFlow": [r"tensor ?flow", r"keras"],
    "PyTorch": [r"py ?torch"],
    "Deep Learning": [r"deep learning", r"neural networks?", r"глубок\w* обучени\w*", r"нейронн\w* сет\w*", r"нейросет\w*",
                      r"aprendizaje profundo", r"apprentissage profond", r"redes neuronales", r"r[ée]seaux de neurones",
                      r"neuronale netze", r"derin [öo]ğrenme", r"глибинн\w* навчанн\w*", r"chuqur o['‘ʻ]rganish",
                      "深度学习", "ディープラーニング", "深層学習", "딥러닝", "التعلم العميق", r"یادگیری عمیق", r"học sâu"],
    "NLP": [r"nlp", r"natural language processing", r"обработк\w* естественн\w* язык\w*", r"procesamiento del lenguaje natural",
            r"traitement (?:automatique )?du langage naturel", "自然语言处理", "自然言語処理", "자연어 처리", r"پردازش زبان طبیعی"],
    "Computer Vision": [r"computer vision", r"opencv", r"компьютерн\w* зрени\w*", r"visi[óo]n (?:artificial|por computador)",
                        r"vision par ordinateur", "计算机视觉", "コンピュータビジョン", "컴퓨터 비전", r"بینایی ماشین"],
    "Cybersecurity": [r"cyber ?security", r"information security", r"infosec", r"penetration testing", r"pentest\w*",
                      r"информационн\w* безопасност\w*", r"кибербезопасност\w*", r"ciberseguridad", r"seguridad inform[áa]tica",
                      r"cybers[ée]curit[ée]", r"s[ée]curit[ée] informatique", r"informationssicherheit", r"it-sicherheit",
                      r"seguran[çc]a da informa[çc][ãa]o", r"sicurezza informatica", r"siber g[üu]venlik", r"bilgi g[üu]venli[ğg]i",
                      r"cyberbezpiecze[ńn]stw\w*", r"інформаційн\w* безпек\w*", r"кібербезпек\w*", r"axborot xavfsizligi",
                      r"kiberxavfsizlik", r"ақпараттық қауіпсіздік", r"киберқауіпсіздік", r"keamanan siber", "网络安全", "信息安全",
                      "情報セキュリティ", "サイバーセキュリティ", "정보보안", "사이버 보안", "الأمن السيبراني", "أمن المعلومات",
                      r"امنیت اطلاعات", r"امنیت سایبری", r"an ninh mạng", r"bảo mật thông tin", r"informatiebeveiliging",
                      r"cybersecurity", "אבטחת מידע", "סייבר"],
    "Networking": [r"computer networks?", r"network administration", r"network engineering", r"cisco", r"ccna", r"ccnp",
                   r"tcp/ip", r"lan/wan", r"администрировани\w* (?:компьютерн\w* )?сет\w*", r"сетев\w* администрировани\w*",
                   r"компьютерн\w* сет\w*", r"redes inform[áa]ticas", r"administraci[óo]n de redes", r"r[ée]seaux informatiques",
                   r"administration r[ée]seau", r"netzwerkadministration", r"netzwerktechnik", r"redes de computadores",
                   r"a[ğg] y[öo]netimi", r"sieci komputerow\w*", r"комп['’]ютерн\w* мереж\w*", r"kompyuter tarmoq\w*",
                   r"jaringan komputer", "网络管理", "ネットワーク管理", "네트워크 관리", "إدارة الشبكات", r"شبکه[\u200c ]?های کامپیوتری",
                   r"quản trị mạng", r"netwerkbeheer"],
    "System Administration": [r"system administration", r"sys ?admin", r"windows server", r"active directory",
                              r"системн\w* администрировани\w*", r"администрировани\w* сервер\w*", r"administraci[óo]n de sistemas",
                              r"administration syst[èe]mes?", r"systemadministration", r"administra[çc][ãa]o de sistemas",
                              r"amministrazione di sistemi", r"sistem y[öo]netimi", r"administrowani\w* system\w*",
                              r"системн\w* адміністрування", r"tizim ma['‘ʻ]muri\w*", "系统管理", "システム管理", "시스템 관리",
                              "إدارة الأنظمة", r"مدیریت سیستم", r"quản trị hệ thống", r"systeembeheer"],
    # ---- healthcare
    "Nursing": [r"nursing", r"registered nurse", r"сестринск\w* дел\w*", r"медсестр\w*", r"медицинск\w* сестр\w*",
                r"enfermer[íi]a", r"enfermer[oa]s?", r"soins infirmiers", r"infirmi[èe]re?s?", r"krankenpflege\w*",
                r"pflegefachkraft", r"pflegefachfrau", r"pflegefachmann", r"enfermagem", r"infermier\w*", r"hem[şs]ire\w*",
                r"piel[ęe]gniar\w*", r"медична сестра", r"медсестр\w*", r"hamshira\w*", r"мейірбике\w*", r"perawat",
                r"keperawatan", "护理", "护士", "看護", "간호", "تمريض", "नर्सिंग", r"پرستاری", r"پرستار", r"điều dưỡng",
                r"verpleegkunde", r"verpleegkundige", "סיעוד", "אחות מוסמכת", r"ҳамшира\w*", r"медайым\w*", r"tibb bacısı",
                r"şepagat uýasy"],
    "Patient Care": [r"patient care", r"caregiv\w*", r"elderly care", r"home care", r"уход\w* за (?:пациент|больн|пожил|лежач)\w*",
                     r"сиделк\w*", r"atenci[óo]n al paciente", r"cuidado de (?:pacientes|personas mayores|ancianos)",
                     r"soins aux patients", r"aide[- ]soignant\w*", r"patientenbetreuung", r"altenpflege\w*", r"seniorenbetreuung",
                     r"cuidado de (?:idosos|pacientes)", r"cuidador\w*", r"assistenza (?:ai pazienti|anziani)", r"badante",
                     r"hasta bak[ıi]m\w*", r"ya[şs]l[ıi] bak[ıi]m\w*", r"opiek\w* (?:nad )?(?:pacjent|osob\w* starsz)\w*",
                     r"догляд\w* за (?:пацієнт|хвор|літн)\w*", r"bemor\w* parvarish\w*", r"қарттар\w* күтім\w*",
                     r"perawatan pasien", "护工", "陪护", "介護", "요양", "رعاية المرضى", "رعاية المسنين", r"مراقبت از (?:بیمار|سالمند)\S*",
                     r"chăm sóc (?:bệnh nhân|người cao tuổi)", r"ouderenzorg", r"thuiszorg", r"patiëntenzorg", "טיפול בקשישים",
                     "סיעוד קשישים"],
    "First Aid": [r"first aid", r"cpr", r"bls", r"перв\w* (?:доврачебн\w* |медицинск\w* )?помощ\w*", r"primeros auxilios",
                  r"premiers secours", r"erste hilfe", r"primeiros socorros", r"primo soccorso", r"ilk yard[ıi]m",
                  r"pierwsz\w* pomoc\w*", r"перш\w* (?:медичн\w* )?допомог\w*", r"birinchi (?:tibbiy )?yordam",
                  r"алғашқы (?:медициналық )?(?:медициналық )?көмек", r"pertolongan pertama", "急救", "応急処置", "응급처치",
                  "الإسعافات الأولية", "प्राथमिक चिकित्सा", r"کمک[\u200c ]?های اولیه", r"sơ cứu", r"eerste hulp", r"ehbo",
                  "עזרה ראשונה", r"биринчи жардам", r"ерии аввалия", r"ilk tibbi yardım", r"ilkinji kömek"],
    "Pharmacy": [r"pharmacy", r"pharmacist", r"pharmaceutical\w*", r"фармаци\w*", r"фармацевт\w*", r"провизор\w*",
                 r"farmac[éeéi]utic\w*", r"farmac[íi]a", r"pharmacie", r"pharmacien\w*", r"apotheke\w*", r"pharmazeut\w*",
                 r"farm[áa]cia", r"farmac[êe]utic\w*", r"eczac[ıi]\w*", r"farmacj\w*", r"farmaceut\w*", r"фармацевт\w*",
                 r"farmatsevt\w*", r"фармацевт\w*", r"apoteker", r"farmasi", "药学", "药剂师", "薬剤師", "약사", "صيدلة", "صيدلي",
                 r"داروسازی", r"داروساز", r"dược sĩ", r"dược phẩm", r"apotheker\w*", "רוקחות", "רוקח"],
    # ---- education
    "Teaching": [r"teaching", r"tutoring", r"lesson planning", r"преподавани\w*", r"педагогическ\w* (?:деятельност|опыт|работ|стаж)\w*",
                 r"репетитор\w*", r"docencia", r"experiencia docente", r"ense[ñn]ante\w*", r"enseignant\w*", r"p[ée]dagogie",
                 r"unterrichten", r"lehrt[äa]tigkeit", r"lehrerfahrung", r"nachhilfe", r"doc[êe]ncia", r"lecionar",
                 r"insegnamento", r"[öo][ğg]retmenlik", r"e[ğg]itmenlik", r"nauczani\w*", r"korepetycj\w*", r"викладанн\w*",
                 r"педагогічн\w* (?:діяльн|досвід|робот)\w*", r"o['‘ʻ]qituvchilik", r"dars berish", r"оқытушылық", r"сабақ беру",
                 r"mengajar", r"pengajaran", "教学", "教学经验", "教職", "강의", "교육 경력", "التدريس", "शिक्षण", r"تدریس",
                 r"giảng dạy", r"lesgeven", r"сабак берүү", r"дарс додан", r"dərs demək", r"müəllimlik",
                 r"mugallymçylyk", r"sapak bermek", "הוראה במוסד", "ניסיון בהוראה"],
    "Early Childhood Education": [r"early childhood(?: education)?", r"preschool", r"kindergarten", r"дошкольн\w* (?:образовани|воспитани|педагог)\w*",
                                  r"воспитател\w*", r"educaci[óo]n infantil", r"petite enfance", r"[ée]ducat(?:eur|rice) de jeunes enfants",
                                  r"fr[üu]hp[äa]dagogik", r"erzieher\w*", r"educa[çc][ãa]o infantil", r"scuola dell['’]infanzia",
                                  r"okul [öo]ncesi", r"wychowani\w* przedszkoln\w*", r"дошкільн\w* (?:освіт|вихов)\w*", r"вихователь\w*",
                                  r"maktabgacha (?:ta['‘ʻ]lim|tarbiya)\w*", r"tarbiyachi\w*", r"мектепке дейінгі", r"тәрбиеші\w*",
                                  r"pendidikan anak usia dini", r"paud", "学前教育", "幼儿教育", "幼児教育", "保育", "유아교육",
                                  "رياض الأطفال", r"پیش[\u200c ]?دبستانی", r"giáo dục mầm non", r"kinderopvang", r"pedagogisch medewerker",
                                  "גננת", "גיל הרך"],
    # ---- hotels, restaurants and shops
    "Cooking": [r"cooking", r"culinary", r"(?:head|sous|pastry|chef[- ]de[- ]partie|line) ?chef", r"chef de cuisine",
                r"chef[- ]cook", r"кулинари\w*", r"приготовлени\w* (?:блюд|пищи|еды)", r"повар\w*", r"кондитер\w*",
                r"cociner[oa]s?", r"cocina profesional", r"cuisinier\w*", r"p[âa]tissi\w*", r"kochen", r"koch/k[öo]chin",
                r"jungkoch", r"konditor\w*", r"cozinheir\w*", r"culin[áa]ri[ao]", r"cuoc[oa]", r"pasticcier\w*", r"aşçı\w*",
                r"pastac[ıi]\w*", r"kucharz\w*", r"cukiernik\w*", r"кухар\w*", r"кондитер\w*", r"oshpaz\w*", r"qandolatchi\w*",
                r"аспаз\w*", r"memasak", r"juru masak", "烹饪", "厨师", "調理", "料理人", "요리", "조리", "طبخ", "طاهي", r"آشپزی",
                r"آشپز", r"nấu ăn", r"đầu bếp", r"koken", "בישול", "טבח", r"ашпоз\w*", r"aşpaz\w*"],
    "Barista": [r"barista\w*", r"бариста", r"latte art", r"латте[- ]арт", "咖啡师", "バリスタ", "바리스타", "باريستا", r"باریستا",
                "בריסטה"],
    "Food Safety": [r"haccp", r"хассп", r"food (?:safety|hygiene)", r"санитарн\w* (?:норм|правил)\w*", r"санпин\w*",
                    r"seguridad alimentaria", r"manipulaci[óo]n de alimentos", r"s[ée]curit[ée] (?:sanitaire|alimentaire)",
                    r"hygi[èe]ne alimentaire", r"lebensmittel(?:sicherheit|hygiene)", r"seguran[çc]a alimentar",
                    r"sicurezza alimentare", r"g[ıi]da g[üu]venli[ğg]i", r"bezpiecze[ńn]stw\w* żywno[śs]ci",
                    r"безпек\w* харчов\w*", r"oziq-ovqat xavfsizligi", r"keamanan pangan", "食品安全", "食品衛生", "식품안전",
                    "سلامة الغذاء", r"ایمنی مواد غذایی", r"an toàn thực phẩm", r"voedselveiligheid", "בטיחות מזון"],
    "Reception": [r"front (?:office|desk)", r"reception(?:ist)?", r"ресепшн\w*", r"ресепшен\w*", r"администратор\w* (?:гостиниц|отел|ресепшн)\w*",
                  r"recepcionista", r"recepci[óo]n de (?:hotel|clientes)", r"r[ée]ceptionniste", r"rezeption\w*", r"empfang",
                  r"recep[çc][ãa]o", r"receptionist\w*", r"receptionist", r"resepsiyon\w*", r"recepcj\w*", r"рецепц\w*",
                  r"resepshn", r"resepsionis", "前台接待", "フロント業務", "ホテルフロント", "프론트 데스크", "موظف استقبال", r"پذیرش هتل", r"lễ tân",
                  r"receptie", r"receptionist(?:e)?", "פקיד קבלה", "דלפק קבלה"],
    "Housekeeping": [r"housekeeping", r"(?<!data )(?<!data-)cleaning", r"janitor\w*", r"уборк\w* (?:помещени|номер|территори)\w*",
                     r"клининг\w*", r"горничн\w*", r"уборщи\w*", r"limpieza(?! de datos)", r"camarer[oa]s? de piso",
                     r"nettoyage(?! de(?:s)? donn[ée]es)", r"femme de chambre", r"(?:geb[äa]ude)?reinigung", r"zimmerm[äa]dchen",
                     r"limpeza(?! de dados)", r"camareira", r"pulizi[ae]", r"temizlik", r"kat hizmetleri", r"sprz[ąa]tani\w*",
                     r"прибиранн\w*", r"покоївк\w*", r"tozalash", r"farrosh\w*", r"тазалау", r"тазалықшы\w*", r"kebersihan",
                     "清洁", "保洁", "客房服务", "清掃", "ハウスキーピング", "청소", "하우스키핑", "تنظيف", "خدمة الغرف",
                     r"نظافت", r"dọn (?:dẹp|phòng)", r"buồng phòng", r"schoonmaak\w*", r"huishouding", "ניקיון", "חדרנות"],
    "Table Service": [r"waiter", r"waitress", r"waiting tables", r"food (?:and beverage )?service", r"f&b service",
                      r"официант\w*", r"camarer[oa]s?(?! de piso)", r"meser[oa]s?", r"serveu(?:r|se)s?", r"chef de rang",
                      r"kellner\w*", r"servicekraft", r"gar[çc]o(?:m|nete)", r"camerier[ei]", r"garson\w*", r"kelner\w*",
                      r"офіціант\w*", r"ofitsiant\w*", r"даяшы\w*", r"pelayan restoran", "服务员", "ウェイター", "ホールスタッフ",
                      "서빙", "نادل", r"گارسون", r"phục vụ bàn", r"medewerker bediening", r"bediening (?:in de )?horeca", "מלצרות", "מלצר"],
    "Cash Handling": [r"cash (?:handling|register|desk)", r"cashier\w*", r"кассов\w* (?:операци|дисциплин|аппарат)\w*",
                      r"работ\w* (?:с|на) касс\w*", r"кассир\w*", r"manejo de (?:caja|efectivo)", r"cajer[oa]s?",
                      r"caissi[èe]re?s?", r"encaissement\w*", r"kassierer\w*", r"kassenf[üu]hrung", r"operador\w* de caixa",
                      r"cassier[ea]", r"kasiyer\w*", r"kasjer\w*", r"касир\w*", r"kassir\w*", r"кассир\w*", r"kasir",
                      "收银", "レジ業務", "レジ打ち", "계산원", "أمين صندوق", "أمين الصندوق", r"صندوقدار", r"thu ngân", r"kassamedewerker\w*",
                      r"kassawerk", "קופאי", "קופאית"],
    "Merchandising": [r"merchandis\w*", r"мерчендайз\w*", r"мерчандайз\w*", r"выкладк\w* товар\w*", r"reposici[óo]n",
                      r"reponedor\w*", r"mise en rayon", r"warenpr[äa]sentation", r"regalbetreuung", r"reposi[çc][ãa]o",
                      r"repositor(?:a|es)?", r"reyon\w*", r"викладк\w* товар\w*", r"mahsulot\w* terish", "陈列", "陳列",
                      r"چیدمان کالا", r"trưng bày (?:hàng|sản phẩm)", r"vakkenvull\w*", "סידור מדפים"],
    # ---- building, factories, warehouses
    "Welding": [r"weld(?:ing|er)s?", r"tig/mig", r"mig/mag", r"mig-mag", r"tig welding", r"сварк\w*", r"сварщик\w*", r"сварочн\w*", r"электросварщик\w*",
                r"soldadura", r"soldador\w*", r"soudure", r"soudeur\w*", r"schwei[ßs](?:en|er|technik)\w*", r"soldagem",
                r"saldatur\w*", r"saldator\w*", r"kaynak[çc][ıi]\w*", r"kaynak i[şs]\w*", r"spawa(?:nie|cz)\w*",
                r"зварю\w*", r"зварник\w*", r"payvand\w*", r"пайвандчи\w*", r"дәнекер\w*", r"pengelasan", r"juru las",
                "焊接", "焊工", "溶接", "용접", "لحام", r"جوشکاری", r"جوشکار", r"thợ hàn", r"lasser\w*", r"laswerk",
                "ריתוך", "רתך", r"ширетүү\w*", r"кафшер\w*"],
    "Electrical Installation": [r"electrical (?:installation|wiring|works?|maintenance)s?", r"electrician", r"электромонтаж\w*",
                                r"электромонтер\w*", r"электрик\w*", r"instalaciones el[ée]ctricas", r"electricista",
                                r"[ée]lectricien\w*", r"[ée]lectricit[ée] (?:du )?b[âa]timent", r"elektroinstallation\w*",
                                r"elektriker\w*", r"elektroniker\w*", r"eletricista", r"instala[çc][õo]es el[ée]tricas",
                                r"elettricista", r"impianti elettrici", r"elektrik tesisat\w*", r"elektrik[çc]i\w*",
                                r"elektryk\w*", r"instalacj\w* elektryczn\w*", r"електромонтаж\w*", r"електрик\w*",
                                r"elektromontaj\w*", r"elektrik montaj\w*", r"elektrik\w* usta\w*", r"электр\w* монтаж\w*",
                                r"электрмонтер\w*", r"instalasi listrik", r"teknisi listrik", "电工", "電気工事", "전기공사",
                                "كهربائي", r"برق[\u200c ]?کار", r"thợ điện", r"elektricien\w*", r"elektrotechnisch installateur",
                                "חשמלאי", r"elektrik ussasy"],
    "Plumbing": [r"plumb(?:ing|er)s?", r"сантехник\w*", r"сантехническ\w*", r"fontaner\w*", r"plomer\w*", r"plomberie",
                 r"plombier\w*", r"sanit[äa]rinstallat\w*", r"anlagenmechaniker shk", r"encanador\w*", r"idraulic[oi]",
                 r"tesisat[çc][ıi]\w*", r"su tesisat\w*", r"hydraulik(?! siłow)", r"сантехнік\w*", r"santexnik\w*", r"сантехник\w*",
                 r"tukang ledeng", "水管工", "管道工", "配管工", "배관공", "سباك", "سباكة", r"لوله[\u200c ]?کش\S*",
                 r"thợ (?:sửa )?ống nước", r"loodgieter\w*", "אינסטלטור", "אינסטלציה"],
    "CNC Machining": [r"cnc", r"чпу", r"токар\w*", r"фрезеров\w*", r"фрезеровщик\w*", r"tornero\w*", r"fresador\w*",
                      r"mecanizado", r"usinage", r"tourneur\w*", r"fraiseur\w*", r"zerspanung\w*", 
                      r"usinagem", r"torneiro\w*", r"tornitor[ei]", r"fresator[ei]", r"torna[çc][ıi]\w*", r"freze[çc]i\w*",
                      r"tokar\w*", r"frezer\w*", r"токар\w*", r"фрезерувальник\w*", r"tokar\w*", r"frezerovsh\w*",
                      r"bubut", "数控", "旋盤", "フライス", "선반", "밀링", "خراطة", r"تراشکاری", r"تراشکار", r"thợ tiện",
                      r"phay cnc", r"draaier\w*", r"verspaning", "חריטה", "כרסום"],
    "PLC Programming": [r"plc", r"scada", r"siemens s7", r"step ?7", r"tia portal", r"плк", r"асу ?тп",
                        r"программировани\w* (?:плк|контроллер\w*)", r"автоматизаци\w* технологическ\w* процесс\w*",
                        r"programaci[óo]n de plc", r"automates? programmables?", r"sps[- ]programmierung", r"speicherprogrammierbar\w*",
                        r"clp", r"programowani\w* sterownik\w*", r"програмуванн\w* (?:плк|контролер\w*)", "可编程控制器",
                        "シーケンサ", r"برنامه[\u200c ]?نویسی plc", r"lập trình plc"],
    "Quality Control": [r"quality (?:control|inspection|management)", r"qc", r"qa/qc", r"контрол\w* качеств\w*",
                        r"управлени\w* качеств\w*", r"control de calidad", r"gesti[óo]n de (?:la )?calidad",
                        r"contr[ôo]le (?:de la )?qualit[ée]", r"gestion de la qualit[ée]", r"qualit[äa]ts(?:kontrolle|sicherung|management)",
                        r"controle de qualidade", r"gest[ãa]o da qualidade", r"controllo (?:di )?qualit[àa]", r"kalite (?:kontrol|y[öo]netim)\w*",
                        r"kontrol\w* jako[śs]ci", r"zarz[ąa]dzani\w* jako[śs]ci[ąa]", r"контрол\w* якост\w*",
                        r"управлінн\w* якіст\w*", r"sifat nazorati", r"sifat menejment\w*", r"сапа\w* бақылау\w*",
                        r"сапа менеджмент\w*", r"kendali mutu", r"kontrol kualitas", r"pengendalian mutu", "质量控制", "质检",
                        "质量管理", "品質管理", "品質保証", "품질관리", "مراقبة الجودة", "ضبط الجودة", "إدارة الجودة",
                        r"کنترل کیفیت", r"مدیریت کیفیت", r"kiểm soát chất lượng", r"quản lý chất lượng", r"kwaliteitscontrole",
                        r"kwaliteitszorg", "בקרת איכות", "אבטחת איכות", r"сапатты көзөмөлдөө", r"назорати сифат", r"keyfiyy[əe]t\w* n[əe]zar[əe]t\w*",
                        r"hil gözegçilig\w*"],
    "Lean Manufacturing": [r"lean(?: manufacturing| production| management| six sigma)?", r"kaizen", r"5s",
                           r"бережлив\w* производств\w*", r"кайдзен", r"manufactura esbelta", r"producci[óo]n ajustada",
                           r"production (?:lean|allég[ée]e)", r"schlanke produktion", r"produ[çc][ãa]o enxuta", r"yal[ıi]n (?:[üu]retim|y[öo]netim)",
                           r"szczupł\w* produkcj\w*", r"ощадлив\w* виробництв\w*", r"tejamkor ishlab chiqarish", "精益", "カイゼン",
                           "改善活動", "린 생산", "الإنتاج الرشيق", r"تولید ناب", r"sản xuất tinh gọn", "ייצור רזה"],
    "Six Sigma": [r"six sigma", r"6 ?sigma", r"шесть сигм", r"6 сигм", r"seis sigma", r"alt[ıi] sigma", "六西格玛", "シックスシグマ",
                  "식스 시그마", "ستة سيجما", r"شش سیگما"],
    "ISO Standards": [r"iso \d{4,5}(?:[:-]\d{4})?", r"iso/iec \d{4,5}", r"isо \d{4,5}", r"исо \d{4,5}", r"стб iso \d+", r"гост р? ?iso \d+"],
    "Occupational Safety": [r"occupational (?:health (?:and|&) )?safety", r"health (?:and|&) safety", r"hse", r"ehs", r"ohs", r"osha",
                            r"nebosh", r"iosh", r"охран\w* труда", r"техник\w* безопасност\w*", r"промышленн\w* безопасност\w*",
                            r"seguridad (?:y salud )?(?:laboral|ocupacional|industrial|en el trabajo)", r"prevenci[óo]n de riesgos laborales",
                            r"s[ée]curit[ée] (?:au|du) travail", r"hygi[èe]ne(?:,| et) s[ée]curit[ée]", r"qhse", r"arbeitsschutz\w*",
                            r"arbeitssicherheit\w*", r"seguran[çc]a do trabalho", r"sicurezza sul lavoro", r"i[şs] g[üu]venli[ğg]i",
                            r"i[şs] sa[ğg]l[ıi][ğg][ıi] ve g[üu]venli[ğg]i", r"bhp", r"охорон\w* праці", r"техніка безпеки",
                            r"mehnat muhofaza\w*", r"xavfsizlik texnikasi", r"еңбек қорғау\w*", r"қауіпсіздік техника\w*",
                            r"keselamatan (?:dan kesehatan )?kerja", r"k3", "安全生产", "职业健康安全", "労働安全", "安全衛生",
                            "산업안전", "안전관리", "السلامة المهنية", "الصحة والسلامة", r"ایمنی و بهداشت کار", r"hse", r"an toàn lao động",
                            r"arbo(?:wet)?", r"veiligheidskunde", r"vca", "בטיחות בעבודה", "ממונה בטיחות", r"эмгек коргоо\w*",
                            r"ҳифзи меҳнат", r"[əe]m[əe]yin m[üu]hafiz[əe]si", r"zähmeti goramak"],
    "Forklift Operation": [r"fork ?lift\w*", r"reach truck", r"погрузчик\w*", r"электропогрузчик\w*", r"штабелер\w*", r"карщик\w*",
                           r"montacargas\w*", r"carretiller[oa]s?", r"carretilla elevadora", r"chariots? [ée]l[ée]vateurs?", r"cariste\w*",
                           r"caces", r"gabelstapler\w*", r"staplerfahrer\w*", r"staplerschein", r"empilhadeir\w*", r"carrell\w* elevator\w*",
                           r"mulettista", r"forklift\w*", r"w[óo]zk\w* wid[łl]ow\w*", r"operator\w* w[óo]zk\w*", r"навантажувач\w*",
                           r"avtoyuklagich\w*", r"yuklagich\w*", r"автотиегіш\w*", r"тиегіш\w*", "叉车", "フォークリフト", "지게차",
                           "رافعة شوكية", r"لیفتراک", r"xe nâng", r"heftruck\w*", "מלגזה", "מלגזן", r"forklift sürücüsü"],
    "Cost Estimating": [r"cost estimat\w*", r"quantity survey\w*", r"bill of quantities", r"boq", r"сметн\w*", r"составлени\w* смет\w*", r"смет\w* документаци\w*",
                        r"сметчик\w*", r"presupuestos de obra", r"mediciones y presupuestos", r"[ée]conomiste de la construction",
                        r"kalkulation", r"baukalkulation", r"or[çc]amenta[çc][ãa]o de obras", r"or[çc]amentista", r"computo metrico",
                        r"metraj", r"hakedi[şs]", r"kosztorys\w*", r"кошторис\w*", r"smeta\w*", "工程造价", "造价", "積算",
                        "적산", r"برآورد (?:هزینه|متره)", r"متره و برآورد", r"dự toán", r"calculator bouw", r"bouwkundig calculator",
                        "אומדן עלויות"],
    # ---- law
    "Contract Management": [r"contract (?:management|drafting|negotiation|law|administration)", r"договорн\w* (?:работ|прав)\w*",
                            r"составлени\w* договор\w*", r"сопровождени\w* договор\w*", r"разработк\w* договор\w*",
                            r"gesti[óo]n de contratos", r"redacci[óo]n de contratos", r"gestion des contrats", r"r[ée]daction de contrats",
                            r"vertrags(?:management|gestaltung|recht|verwaltung)", r"gest[ãa]o de contratos", r"elabora[çc][ãa]o de contratos",
                            r"gestione (?:dei )?contratti", r"redazione (?:di )?contratti", r"s[öo]zle[şs]me (?:y[öo]netimi|haz[ıi]rlama)\w*",
                            r"zarz[ąa]dzani\w* umow\w*", r"przygotowywani\w* umów", r"договірн\w* робот\w*", r"складанн\w* договор\w*",
                            r"shartnoma\w* tuzish", r"shartnoma\w* bilan ishlash", r"шартнома\w* тузиш", r"келісімшарт\w* жасау",
                            r"manajemen kontrak", r"penyusunan kontrak", "合同管理", "合同起草", "契約管理", "契約書作成", "계약 관리",
                            "إدارة العقود", "صياغة العقود", r"مدیریت قرارداد\S*", r"تنظیم قرارداد\S*", r"quản lý hợp đồng",
                            r"soạn thảo hợp đồng", r"contractbeheer", r"contractmanagement", "ניהול חוזים", "ניסוח חוזים",
                            r"келишим\w* түзүү", r"müqavil[əe]\w* hazırlanması", r"şertnama\w* düzmek"],
    "Compliance": [r"compliance", r"aml", r"kyc", r"anti[- ]money laundering", r"комплаенс\w*", r"комплаєнс\w*",
                   r"противодействи\w* отмывани\w*", r"под/фт", r"cumplimiento normativo", r"prevenci[óo]n de blanqueo",
                   r"conformit[ée] r[ée]glementaire", r"lutte anti[- ]blanchiment", r"geldw[äa]sche\w*", r"conformit[àa] normativa",
                   r"antiriciclaggio", r"uyumluluk", r"mevzuata uyum", r"zgodno[śs][ćc] z przepisami", r"przeciwdziałani\w* pranie",
                   r"фінансов\w* моніторинг\w*", r"kepatuhan", "合规", "反洗钱", "コンプライアンス", "컴플라이언스", "الامتثال",
                   "مكافحة غسل الأموال", r"مبارزه با پولشویی", r"tuân thủ", r"phòng chống rửa tiền", r"witwassen",
                   "ציות", "רגולציה", "הלבנת הון"],
    "Data Protection": [r"gdpr", r"rgpd", r"dsgvo", r"data (?:protection|privacy)", r"защит\w* персональн\w* данн\w*", r"152-фз",
                        r"protecci[óo]n de datos", r"protection des donn[ée]es", r"datenschutz\w*", r"lgpd", r"prote[çc][ãa]o de dados",
                        r"protezione dei dati", r"privacy", r"kvkk", r"ki[şs]isel verilerin korunmas[ıi]", r"ochron\w* danych\w*",
                        r"rodo", r"захист\w* персональн\w* дан\w*", r"shaxsga doir ma['‘ʻ]lumotlar", r"дербес деректер\w*",
                        r"pelindungan data", "个人信息保护", "数据保护", "個人情報保護", "개인정보보호", "حماية البيانات", r"حفاظت از داده\S*",
                        r"حریم خصوصی", r"bảo vệ dữ liệu", r"gegevensbescherming", r"privacywetgeving", "הגנת מידע", "הגנת פרטיות"],
    "Litigation": [r"litigation", r"court representation", r"судебн\w* (?:практик|представительств|спор|работ|защит|делопроизводств)\w*",
                   r"представительств\w* (?:интересов )?(?:в|во) суд\w*", r"арбитражн\w* (?:процесс|спор|суд)\w*", r"litigios?",
                   r"litigaci[óo]n", r"procesal", r"contentieux", r"prozessf[üu]hrung", r"prozessvertretung", r"lit[íi]gio\w*",
                   r"contencioso", r"contenzioso", r"dava (?:takibi|y[öo]netimi)", r"post[ęe]powani\w* s[ąa]dow\w*",
                   r"судов\w* (?:практик|представництв|спор)\w*", r"sud\w* (?:vakillik|ishlari)\w*", r"сот\w* (?:өкілдік|істер)\w*",
                   r"litigasi", r"beracara", "诉讼", "訴訟", "소송", "التقاضي", r"دعاوی", r"وکالت دعاوی", r"tranh tụng",
                   r"procesvoering", r"procespraktijk", "ליטיגציה", r"сот\w* өкүлчүлүк"],
    "Corporate Law": [r"corporate (?:law|legal|governance)", r"m&a", r"mergers (?:and|&) acquisitions", r"корпоративн\w* (?:прав|прак|управлени)\w*",
                      r"слияни\w* и поглощени\w*", r"derecho (?:corporativo|societario|mercantil)", r"droit des (?:soci[ée]t[ée]s|affaires)",
                      r"gesellschaftsrecht", r"direito (?:societ[áa]rio|empresarial)", r"diritto (?:societario|commerciale)",
                      r"[şs]irketler hukuku", r"ticaret hukuku", r"prawo (?:sp[óo][łl]ek|handlowe)", r"корпоративн\w* прав\w*",
                      r"korporativ huquq", r"корпоративтік құқық", r"hukum perusahaan", "公司法", "并购", "会社法", "회사법",
                      "قانون الشركات", r"حقوق (?:شرکت\S*|تجارت)", r"luật doanh nghiệp", r"ondernemingsrecht", r"vennootschapsrecht",
                      "דיני חברות", "דיני תאגידים"],
    # ---- office
    "Office Administration": [r"office (?:management|administration|manager|coordinator)", r"administrative (?:support|assistant)",
                              r"secretar(?:ial|y)", r"офис[- ]менеджмент\w*", r"офис[- ]менеджер\w*", r"административн\w* (?:поддержк|сопровождени)\w*",
                              r"административно[- ]хозяйственн\w*", r"секретар\w*", r"secretariado", r"labores de secretar[íi]a",
                              r"administraci[óo]n de oficina", r"gesti[óo]n administrativa", r"asistente administrativ[oa]",
                              r"assistanat", r"gestion administrative", r"assistant\w* administrati\w*", r"secr[ée]tariat",
                              r"b[üu]ro(?:management|organisation|kauf\w*)", r"sekretariat\w*", r"assistente administrativ[oa]",
                              r"rotinas administrativas", r"segreteria", r"ofis y[öo]netimi", r"sekreterlik", r"idari i[şs]ler",
                              r"prace biurowe", r"asystent\w* biura", r"офіс[- ]менеджер\w*", r"офіс[- ]менеджмент\w*",
                              r"ofis[- ]menejer\w*", r"kotib\w*", r"кеңсе\w*", r"хатшы\w*", r"administrasi perkantoran", r"sekretaris",
                              "行政管理", "办公室管理", "行政助理", "秘书", "一般事務", "庶務", "秘書", "사무 관리", "비서",
                              "إدارة المكاتب", "سكرتارية", r"امور دفتری", r"منشی", r"hành chính văn phòng", r"thư ký",
                              r"secretariaat", r"officemanagement", r"managementassistent\w*", "ניהול משרד", "מזכירות",
                              r"катчы\w*", r"котиб\w*", r"katib\w*", r"sekretar\w*"],
    "Document Management": [r"document (?:management|control|flow)", r"records management", r"документооборот\w*",
                            r"(?<!кадровое )(?<!кадрового )(?<!кадровым )(?<!кадровом )делопроизводств\w*", r"архивн\w* дел\w*",
                            r"gesti[óo]n documental", r"control documental", r"gestion (?:[ée]lectronique )?(?:des )?documents?",
                            r"gestion documentaire", r"dokumenten(?:management|verwaltung)", r"ablage", r"gest[ãa]o (?:de documentos|documental)",
                            r"gest[ãa]o de arquivos", r"gestione documentale", r"dok[üu]man y[öo]netimi", r"evrak (?:takibi|y[öo]netimi)",
                            r"obieg dokument[óo]w", r"документообіг\w*", r"(?<!кадрове )(?<!кадрового )діловодств\w*",
                            r"(?<!kadrlar )(?<!kadr )ish yuritish", r"hujjat aylanish\w*", r"hujjatlar bilan ishlash",
                            r"(?<!кадрлық )іс жүргізу", r"құжат айналым\w*", r"pengelolaan dokumen", r"kearsipan", "文档管理", "文书",
                            "文書管理", "문서 관리", "إدارة الوثائق", "الأرشفة", r"مدیریت اسناد", r"بایگانی", r"quản lý (?:tài liệu|văn bản|hồ sơ)",
                            r"văn thư", r"documentbeheer", r"archivering", "ניהול מסמכים", "תיוק", r"иш кагаздарын жүргүзүү",
                            r"kargüzarlıq", r"resminama dolanyşyg\w*"],
    "Data Entry": [r"data entry", r"ввод\w* данн\w*", r"набор\w* текст\w*", r"captura de datos", r"entrada de datos", r"digitaci[óo]n",
                   r"saisie de donn[ée]es", r"saisie informatique", r"dateneingabe", r"datenerfassung", r"digita[çc][ãa]o",
                   r"entrada de dados", r"inserimento dati", r"veri giri[şs]\w*", r"wprowadzani\w* danych", r"введенн\w* даних",
                   r"ma['‘ʻ]lumot\w* kirit\w*", r"деректер\w* енгізу", r"entri data", "数据录入", "データ入力",
                   "데이터 입력", "إدخال البيانات", r"ورود (?:داده|اطلاعات)", r"nhập liệu", r"data[- ]?invoer", "הקלדת נתונים",
                   "הזנת נתונים"],
    "Call Centre": [r"call[- ]?cent(?:er|re)", r"contact[- ]?cent(?:er|re)", r"telemarketing", r"колл?[- ]?центр\w*",
                    r"контакт[- ]?центр\w*", r"телемаркетинг\w*", r"centro de (?:llamadas|contacto|atendimento)", r"centre d['’]appels",
                    r"t[ée]l[ée]conseill\w*", r"callcenter", r"servicecenter", r"[çc]a[ğg]r[ıi] merkezi",
                    r"kol-markaz", r"call-markaz", r"байланыс орталығы", "呼叫中心", "コールセンター", "콜센터", "مركز اتصال",
                    "مركز الاتصال", r"مرکز تماس", r"tổng đài viên", r"klantcontactcentrum", "מוקד שירות", "מוקדנ"],
    # ---- finance
    "Financial Reporting": [r"financial (?:reporting|statements)", r"management reporting", r"финансов\w* отчетност\w*",
                            r"бухгалтерск\w* отчетност\w*", r"налогов\w* отчетност\w*", r"составлени\w* отчетност\w*",
                            r"reportes financieros", r"estados financieros", r"informes financieros", r"reporting financier",
                            r"[ée]tats financiers", r"finanzberichterstattung", r"jahresabschl[üu]ss\w*", r"relat[óo]rios financeiros",
                            r"demonstra[çc][õo]es financeiras", r"bilancio d['’]esercizio", r"reporting finanziario",
                            r"mali tablo\w*", r"finansal raporlama", r"sprawozda\w* finansow\w*", r"фінансов\w* звітн\w*",
                            r"moliyaviy hisobot\w*", r"қаржылық есептілік", r"laporan keuangan", "财务报告", "财务报表", "財務諸表",
                            "決算", "재무제표", "재무 보고", "التقارير المالية", "القوائم المالية", r"صورت[\u200c ]?های مالی",
                            r"گزارشگری مالی", r"báo cáo tài chính", r"financi[ëe]le verslaggeving", r"jaarrekening\w*", "דוחות כספיים",
                            r"maliyy[əe] hesabat\w*", r"maliýe hasabat\w*", r"финанс\w* отчет\w*"],
    "Management Accounting": [r"management accounting", r"managerial accounting", r"cost accounting", r"controlling",
                              r"управленческ\w* учет\w*", r"контроллинг\w*", r"калькуляци\w* себестоимост\w*",
                              r"contabilidad (?:de costos|de costes|de gesti[óo]n|anal[íi]tica)", r"comptabilit[ée] analytique",
                              r"contr[ôo]le de gestion", r"kostenrechnung", r"kosten- und leistungsrechnung",
                              r"contabilidade (?:gerencial|de custos)", r"contabilit[àa] analitica", r"controllo di gestione",
                              r"maliyet muhasebesi", r"y[öo]netim muhasebesi", r"rachunkowo[śs][ćc] zarz[ąa]dcz\w*",
                              r"управлінськ\w* облік\w*", r"boshqaruv hisobi", r"басқару есебі", r"akuntansi (?:manajemen|biaya)",
                              "管理会计", "成本会计", "管理会計", "原価計算", "관리회계", "원가회계", "المحاسبة الإدارية",
                              "محاسبة التكاليف", r"حسابداری (?:مدیریت|صنعتی|بهای تمام شده)", r"kế toán quản trị", r"kostprijsberekening",
                              "חשבונאות ניהולית", "תמחיר"],
    "QuickBooks": [r"quick ?books"],
    "Xero": [r"xero"],
    "Microsoft Dynamics": [r"(?:ms |microsoft )dynamics(?: 365| ax| nav| crm| gp)?", r"dynamics (?:365|ax|nav|gp)", r"navision"],
    "Credit Analysis": [r"credit (?:analysis|risk|scoring|assessment)", r"underwriting", r"кредитн\w* (?:анализ|риск|скоринг)\w*",
                        r"андеррайтинг\w*", r"an[áa]lisis (?:de )?cr[ée]dito", r"riesgo de cr[ée]dito", r"analyse (?:de )?cr[ée]dit",
                        r"risque de cr[ée]dit", r"kredit(?:analyse|risiko|pr[üu]fung)", r"an[áa]lise de cr[ée]dito",
                        r"risco de cr[ée]dito", r"analisi (?:del )?credito", r"rischio di credito", r"kredi (?:analizi|riski|tahsis)\w*",
                        r"analiz\w* kredytow\w*", r"ryzyk\w* kredytow\w*", r"кредитн\w* (?:аналіз|ризик)\w*", r"kredit (?:tahlil|riski)\w*",
                        r"несие\w* (?:талдау|тәуекел)\w*", r"analisis kredit", r"risiko kredit", "信贷分析", "信用风险", "与信審査",
                        "信用リスク", "신용분석", "신용위험", "تحليل الائتمان", "مخاطر الائتمان", r"تحلیل اعتبار\S*", r"ریسک اعتباری",
                        r"thẩm định tín dụng", r"rủi ro tín dụng", r"kredietanalyse", r"kredietrisico", "ניתוח אשראי", "סיכוני אשראי"],
    # ---- marketing and design
    "Market Research": [r"market(?:ing)? research", r"market analysis", r"маркетингов\w* исследовани\w*", r"исследовани\w* рынк\w*",
                        r"анализ\w* рынк\w*", r"investigaci[óo]n de mercados?", r"estudios? de mercado", r"[ée]tudes? de march[ée]",
                        r"marktforschung", r"marktanalyse\w*", r"pesquisa de mercado", r"an[áa]lise de mercado", r"ricerch\w* di mercato",
                        r"analisi di mercato", r"pazar ara[şs]t[ıi]rma\w*", r"pazar analizi", r"badani\w* rynk\w*", r"analiz\w* rynk\w*",
                        r"маркетингов\w* досліджен\w*", r"аналіз\w* ринк\w*", r"bozor\w* tadqiqot\w*", r"bozor\w* tahlil\w*",
                        r"нарықты (?:зерттеу|талдау)", r"riset pasar", r"analisis pasar", "市场调研", "市场研究", "市场分析",
                        "市場調査", "시장 조사", "시장 분석", "أبحاث السوق", "دراسة السوق", r"تحقیقات بازار", r"تحلیل بازار",
                        r"nghiên cứu thị trường", r"phân tích thị trường", r"marktonderzoek", r"marktanalyse", "מחקר שוק",
                        r"bazar\w* t[əe]dqiqat\w*", r"bazar\w* t[əe]hlil\w*"],
    "Brand Management": [r"brand management", r"(?<!employer )branding", r"brand strategy", r"бренд[- ]?менеджмент\w*",
                         r"(?<!hr[- ])(?<!hr )брендинг\w*", r"управлени\w* бренд\w*", r"gesti[óo]n de marcas?", r"gestion de (?:la )?marque",
                         r"markenf[üu]hrung", r"markenmanagement", r"gest[ãa]o de marcas?", r"gestione del marchio", r"marka y[öo]netimi",
                         r"zarz[ąa]dzani\w* mark[ąa]", r"управлінн\w* бренд\w*", r"brend\w* boshqaruv\w*", r"брендті басқару",
                         r"manajemen merek", "品牌管理", "ブランド管理", "ブランディング", "브랜드 관리", "إدارة العلامة التجارية",
                         r"مدیریت برند", r"برندینگ", r"quản lý thương hiệu", r"merkbeheer", r"merkmanagement", "ניהול מותג", "מיתוג"],
    "Public Relations": [r"public relations", r"media relations", r"press relations", r"pr[- ](?:manager|management|campaigns?|strategy|менеджер\w*|менеджмент\w*|кампани\w*|специалист\w*)",
                         r"связ\w* с общественност\w*", r"работ\w* со сми", r"relaciones p[úu]blicas", r"comunicaci[óo]n corporativa",
                         r"relations (?:publiques|presse|m[ée]dias)", r"[öo]ffentlichkeitsarbeit", r"pressearbeit", r"rela[çc][õo]es p[úu]blicas",
                         r"assessoria de imprensa", r"relazioni pubbliche", r"ufficio stampa", r"halkla ili[şs]kiler", r"public relations",
                         r"zwi[ąa]zk\w* z mediami", r"зв['’]язк\w* з громадськ\w*", r"jamoatchilik bilan aloqa\w*", r"қоғаммен байланыс\w*",
                         r"hubungan masyarakat", r"humas", "公共关系", "公关", "広報", "홍보", "العلاقات العامة", r"روابط عمومی",
                         r"quan hệ công chúng", r"pers(?:voorlichting|relaties)", "יחסי ציבור", r"ictimaiyy[əe]tl[əe] [əe]laq[əe]l[əe]r"],
    "Event Management": [r"event (?:management|planning|organi[sz]ation|coordination)", r"организаци\w* (?:мероприяти|событи|корпоратив|конференци|выстав)\w*",
                         r"ивент\w*", r"event[- ]?менеджмент\w*", r"organizaci[óo]n de eventos", r"gesti[óo]n de eventos",
                         r"organisation d['’][ée]v[ée]nements", r"[ée]v[ée]nementiel", r"veranstaltungs(?:management|organisation|planung)",
                         r"eventmanagement", r"eventorganisation", r"organiza[çc][ãa]o de eventos", r"gest[ãa]o de eventos",
                         r"organizzazione (?:di )?eventi", r"etkinlik (?:y[öo]netimi|organizasyonu|planlama)", r"organizacj\w* (?:wydarze[ńn]|event[óo]w|imprez)",
                         r"організаці\w* (?:заход|поді)\w*", r"tadbir\w* tashkil\w*", r"іс-шара\w* ұйымдастыру", r"manajemen acara",
                         r"penyelenggaraan acara", "活动策划", "活动管理", "イベント企画", "イベント運営", "이벤트 기획", "행사 기획",
                         "تنظيم الفعاليات", "إدارة الفعاليات", r"برگزاری (?:رویداد|همایش|مراسم)\S*", r"tổ chức sự kiện",
                         r"evenementen(?:organisatie|planning)", "הפקת אירועים", "ניהול אירועים", r"t[əe]dbirl[əe]rin t[əe]şkili"],
    "Graphic Design": [r"graphic design\w*", r"графическ\w* дизайн\w*", r"дизайн\w* (?:полиграфи|логотип|баннер)\w*", r"dise[ñn]o gr[áa]fico",
                       r"graphisme", r"graphiste", r"design graphique", r"grafikdesign\w*", r"mediengestalt\w*", r"design gr[áa]fico",
                       r"designer gr[áa]fico", r"grafica pubblicitaria", r"graphic designer", r"grafik tasar[ıi]m\w*",
                       r"projektowani\w* graficzn\w*", r"grafik\w* komputerow\w*", r"графічн\w* дизайн\w*", r"grafik dizayn\w*",
                       r"графикалық дизайн", r"desain grafis", "平面设计", "グラフィックデザイン", "그래픽 디자인", "تصميم جرافيك",
                       "التصميم الجرافيكي", r"طراحی گرافیک", r"thiết kế đồ họa", r"grafisch ontwerp\w*", "עיצוב גרפי",
                       r"qrafik dizayn", r"графикалык дизайн", r"тарроҳии график\w*"],
    "Video Editing": [r"video ?(?:editing|editor|montage|production)", r"видео ?монтаж\w*", r"монтаж\w* видео\w*", r"видеомонтажер\w*",
                      r"premiere pro", r"after effects", r"final cut(?: pro)?", r"davinci resolve", r"edici[óo]n de v[íi]deo",
                      r"montaje de v[íi]deo", r"montage vid[ée]o", r"monteur vid[ée]o", r"videoschnitt", r"videobearbeitung",
                      r"edi[çc][ãa]o de v[íi]deo", r"montaggio video", r"video kurgu", r"video d[üu]zenleme", r"monta[żz]\w* wideo",
                      r"монтаж\w* відео", r"відеомонтаж\w*", r"video montaj\w*", r"бейне ?монтаж\w*", r"editing video", "视频剪辑",
                      "動画編集", "映像編集", "영상 편집", "مونتاج الفيديو", "مونتاج", r"تدوین (?:ویدیو|فیلم)", r"dựng (?:video|phim)",
                      r"chỉnh sửa video", r"videobewerking", r"videomontage", "עריכת וידאו"],
    "CorelDRAW": [r"corel ?draw", r"corel"],
    "InDesign": [r"(?:adobe )?indesign"],
    # ---- languages work and personal qualities
    "Translation": [r"translations?", r"translating", r"translator\w*", r"interpreting", r"interpreter", r"переводчик\w*",
                    r"(?:письменн|устн|синхронн|последовательн|техническ|юридическ)\w* перевод\w*", r"перевод\w* (?:текст|документ)\w*",
                    r"traducci[óo]n", r"traductor\w*", r"int[ée]rprete", r"traduction\w*", r"traduct(?:eur|rice)\w*",
                    r"interpr[ée]tariat", r"[üu]bersetz\w*", r"dolmetsch\w*", r"tradu[çc][ãa]o", r"tradutor\w*", r"traduzion\w*",
                    r"tradutt\w*", r"interprete", r"[çc]eviri\w*", r"terc[üu]man\w*", r"t[łl]umacz\w*", r"перекладач\w*",
                    r"переклад\w*", r"tarjimon\w*", r"tarjima qil\w*", r"tarjimalar", r"аудармашы\w*", r"аударма", r"penerjemah\w*",
                    r"penerjemahan", r"juru bahasa", "翻译", "口译", "翻訳", "通訳", "번역", "통역", "الترجمة", "مترجم", r"ترجمه",
                    r"مترجم", r"(?:biên|phiên) dịch", r"vertal\w*", r"tolk(?:en)?", "תרגום", "מתרגם", r"котормочу\w*", r"тарҷумон\w*",
                    r"t[əe]rc[üu]m[əe]çi\w*", r"terjimeçi\w*"],
    "Problem Solving": [r"problem[- ]solving", r"решени\w* проблем\w*", r"решени\w* (?:сложн\w* )?задач\w*", r"resoluci[óo]n de problemas",
                        r"r[ée]solution de probl[èe]mes", r"probleml[öo]sung\w*", r"resolu[çc][ãa]o de problemas",
                        r"risoluzione (?:dei )?problemi", r"problem [çc][öo]zme", r"rozwi[ąa]zywani\w* problem[óo]w",
                        r"вирішенн\w* проблем", r"muammo\w* hal qil\w*", r"мәселе\w* шешу", r"pemecahan masalah", "解决问题",
                        "問題解決", "문제 해결", "حل المشكلات", r"حل مسئله", r"حل مسأله", r"giải quyết vấn đề", r"probleemoplossend\w*",
                        "פתרון בעיות", r"probleml[əe]rin h[əe]lli"],
    "Critical Thinking": [r"critical thinking", r"analytical (?:thinking|skills|mind)", r"критическ\w* мышлени\w*", r"аналитическ\w* (?:мышлени|склад|способност)\w*",
                          r"pensamiento (?:cr[íi]tico|anal[íi]tico)", r"esprit (?:critique|d['’]analyse)", r"pens[ée]e critique",
                          r"(?:kritisches|analytisches) denken", r"pensamento (?:cr[íi]tico|anal[íi]tico)", r"pensiero critico",
                          r"(?:ele[şs]tirel|analitik) d[üu][şs][üu]nme", r"krytyczn\w* my[śs]leni\w*", r"analityczn\w* my[śs]leni\w*",
                          r"критичн\w* мисленн\w*", r"аналітичн\w* мисленн\w*", r"(?:tanqidiy|analitik) fikrlash", r"сыни (?:тұрғыдан )?ойлау",
                          r"аналитикалық ойлау", r"berpikir (?:kritis|analitis)", "批判性思维", "分析能力", "批判的思考", "論理的思考",
                          "비판적 사고", "분석적 사고", "التفكير النقدي", "التفكير التحليلي", r"تفکر (?:انتقادی|تحلیلی)", r"tư duy (?:phản biện|phân tích)",
                          r"(?:kritisch|analytisch) denk\w*", "חשיבה (?:ביקורתית|אנליטית)", r"(?:t[əe]nqidi|analitik) t[əe]f[əe]kk[üu]r"],
    "Stress Resistance": [r"stress (?:resistan\w*|tolerance|management)", r"(?:working|work well) under pressure", r"стрессоустойчив\w*",
                          r"стресостійк\w*", r"resistencia al estr[ée]s", r"trabajo bajo presi[óo]n", r"r[ée]sistance au stress",
                          r"gestion du stress", r"belastbar\w*", r"stressresisten\w*", r"resist[êe]ncia (?:ao|a) (?:estresse|press[ãa]o)",
                          r"resistenza allo stress", r"stres(?:e dayan[ıi]kl[ıi]\w*| y[öo]netimi)", r"odporno[śs][ćc] na stres",
                          r"stressga chidaml\w*", r"стресске төзімді\w*", r"tahan (?:tekanan|stres)", "抗压", "ストレス耐性", "스트레스 관리",
                          r"مقاومت در برابر (?:استرس|فشار)", r"chịu (?:được )?áp lực", r"stressbestendig\w*", "עמידות בלחץ",
                          r"стресске туруктуу\w*", r"str[eе]s[əe] davaml[ıi]\w*", r"strese çydamly"],
}
assert not set(MORE_SKILLS) & set(SKILLS), set(MORE_SKILLS) & set(SKILLS)
SKILLS.update({_skill: [_persian_letters(x) for x in _patterns] for _skill, _patterns in MORE_SKILLS.items()})

# Languages that can be found in CVs and required in vacancies (ISO 639 codes).
WORLD_LANGUAGES = [
    "en", "zh", "hi", "es", "fr", "ar", "bn", "pt", "ru", "ur", "id", "de", "ja", "pa", "mr",
    "te", "tr", "ta", "vi", "ko", "it", "fa", "th", "gu", "kn", "ml", "pl", "uk", "ro", "nl",
    "el", "cs", "sv", "hu", "be", "kk", "uz", "ky", "tg", "tk", "az", "hy", "ka", "he", "mn",
    "bg", "sr", "hr", "sk", "sl", "mk", "bs", "sq", "lt", "lv", "et", "fi", "da", "no", "is",
    "ga", "ca", "eu", "gl", "ms", "fil", "km", "lo", "my", "ne", "si", "ps", "ku", "sw", "am",
    "ha", "yo", "ig", "zu", "xh", "af", "so",
]
# Languages whose names are also matched in CVs (the interface languages).
NAME_LOCALES = [
    "en", "ru", "uk", "kk", "uz", "uz_Cyrl", "es", "fr", "de", "pt", "it", "tr", "pl", "ar", "hi", "zh", "ja", "ko", "id",
    "ky", "tg", "az", "tk", "fa", "vi", "nl", "he", "ur", "bn", "th", "ro", "el", "cs", "ka", "hy",
]
_EXTRA_LANGUAGE_NAMES = {
    "en": ["英文"], "zh": ["mandarin", "putonghua", "普通话", "汉语"], "fa": ["farsi"],
    "ky": ["кыргыз\\w*"], "fil": ["filipino", "tagalog"],
}


def _language_patterns() -> tuple[dict[str, list[str]], dict[str, str]]:
    """Patterns for every language name in every NAME_LOCALES language."""
    english = Locale("en").languages
    patterns: dict[str, list[str]] = {}
    codes: dict[str, str] = {}
    for code in WORLD_LANGUAGES:
        name = english.get(code)
        if not name:
            continue
        name = name.split(" (")[0]
        codes[name] = code
        pats = {re.escape(name.lower())}
        for loc in dict.fromkeys(NAME_LOCALES + [code]):
            try:
                local = Locale.parse(loc).languages.get(code)
            except Exception:
                continue
            if local:
                pats.add(_name_pattern(local.lower(), loc))
        pats.update(_EXTRA_LANGUAGE_NAMES.get(code, []))
        patterns[name] = sorted(p for p in pats if p)
    return patterns, codes


# Letters that are often typed without their accents.
_RO_PLAIN = str.maketrans({"ă": "[ăa]", "â": "[âa]", "î": "[îi]", "ș": "[șşs]", "ş": "[șşs]", "ț": "[țţt]", "ţ": "[țţt]"})
_CS_PLAIN = str.maketrans({
    "á": "[áa]", "č": "[čc]", "ď": "[ďd]", "é": "[ée]", "ě": "[ěe]", "í": "[íi]", "ň": "[ňn]", "ó": "[óo]",
    "ř": "[řr]", "š": "[šs]", "ť": "[ťt]", "ú": "[úu]", "ů": "[ůu]", "ý": "[ýy]", "ž": "[žz]",
})
_EL_PLAIN = str.maketrans({
    "ά": "[άα]", "έ": "[έε]", "ή": "[ήη]", "ί": "[ίιϊΐ]", "ό": "[όο]", "ύ": "[ύυϋΰ]", "ώ": "[ώω]",
})


def _name_pattern(name: str, loc: str) -> str:
    """A pattern for a language name in a given language, allowing grammatical endings."""
    name = name.replace("ё", "е").replace("i̇", "i")  # Turkish İ lowercases to i + dot
    if loc == "kk":
        name = re.sub(r" тілі$", "", name)
        return re.escape(name) + r"(?:\s+тіл\w*|ша)?" if len(name) > 3 else ""
    if loc == "uz":
        base = re.sub(r"cha$", "", name)
        pattern = re.escape(base) + r"(?:cha|\s+tili\w*)" if len(base) > 2 else ""
        return re.sub(r"[‘’ʻʼ']", "['‘’ʻʼ`]?", pattern)  # o‘zbek, o'zbek, o`zbek, ozbek
    if loc == "uz_Cyrl":
        base = re.sub(r"ча$", "", name)
        return re.escape(base) + r"(?:ча|\s+тили\w*)" if len(base) > 2 else ""
    if loc == "id":
        return r"bahasa\s+" + re.escape(name)
    if loc == "ky":  # англисче, англис тили
        base = re.sub(r"(?:ча|че|чо)$", "", name)
        return re.escape(base) + r"(?:ча|че|чо|\s+тил\w*)" if len(base) > 2 else ""
    if loc == "tg":  # англисӣ, забони англисӣ (ӣ is often typed as и)
        base = re.sub(r"ӣ$", "", name)
        return re.escape(base) + r"[ӣи]" if len(base) > 2 else ""
    if loc in ("az", "tk"):  # ingilis dili, ingiliscə / iňlis dili
        base = re.sub(r" dili$", "", name)
        pattern = re.escape(base) + (r"(?:\s+dil\w*|c[aəe])?" if len(base) > 3 else r"(?:\s+dil\w*|c[aəe])")
        return pattern.replace("ň", "[ňn]").replace("ý", "[ýy]").replace("ä", "[äa]")
    if loc in ("fa", "ur"):
        return _persian_letters(re.escape(name))
    if loc == "th":  # short names (ไทย, จีน) also mean the country: only after ภาษา ("language")
        return re.escape(name) if len(name) >= 5 else r"ภาษา\s*" + re.escape(name)
    if loc == "bn":
        return re.escape(name) if len(name) >= 4 else re.escape(name) + r"\s*ভাষা"
    if loc == "ro":  # engleză, engleza, limba engleză, englezei
        if name == "română":  # plain "romana" is also Italian and Spanish for "Roman"
            return r"rom[âa]n(?:ă|ei)|român[ăa]|limba\s+romana"
        base = re.sub(r"[ăa]$", "", name)
        if len(base) < 3:
            return ""
        return re.escape(base).translate(_RO_PLAIN) + (r"(?:[ăa]|ei|e)" if base != name else "")
    if loc == "cs":  # angličtina, angličtinu, anglictina, anglický jazyk
        if " " in name or len(name) <= 5:
            return re.escape(name).translate(_CS_PLAIN)
        patterns = [re.escape(name[:-2]) + r"\w*"]
        adjective = re.sub(r"čtina$", "ck", re.sub(r"ština$", "sk", name.replace("němčina", "německ")))
        if adjective != name:
            patterns.append(re.escape(adjective) + r"\w*\s+jazyk\w*")
        return "|".join(patterns).translate(_CS_PLAIN)
    if loc == "el":  # αγγλικά, γνώση αγγλικών, αγγλική γλώσσα, ΑΓΓΛΙΚΑ (capitals go without accents)
        if not name.endswith("ά") or len(name) < 6:
            return re.escape(name).translate(_EL_PLAIN)
        return re.escape(name[:-1]).translate(_EL_PLAIN) + r"(?:[άα]|[ώω]ν|[ήη]\s+γλ[ώω]σσα)"
    if loc == "ka":  # ინგლისური, ინგლისურის, ინგლისურად
        base = re.sub(r"ი$", "", name)
        return re.escape(base) + r"\w*" if base != name and len(base) >= 4 else re.escape(name)
    if loc == "hy":  # անգլերեն, անգլերենի, անգլերենով
        return re.escape(name) + r"\w*" if len(name) >= 4 else re.escape(name)
    if loc in ("ru", "uk", "be", "pl", "cs", "sk", "bg", "sr", "hr", "sl", "mk"):
        if " " not in name and len(name) > 5:
            return re.escape(name[:-2]) + r"\w*"
    if loc in ("de", "tr", "fi", "hu", "az", "ky", "tk"):
        return re.escape(name) + r"\w*" if len(name) > 3 else ""
    if re.fullmatch(r"[a-z]{1,3}", name):
        return ""  # too short to search for safely
    return re.escape(name)


LANGUAGES, LANGUAGE_CODES = _language_patterns()


def display_language(name: str, ui_language: str = "en") -> str:
    """'English' shown in the interface language: 'английский', 'inglés', '英语'."""
    code = LANGUAGE_CODES.get(name)
    if not code:
        return name
    try:
        local = Locale.parse(ui_language).languages.get(code)
    except Exception:
        local = None
    if not local:
        return name
    if ui_language.split("_")[0] == "id" and not local.lower().startswith("bahasa"):
        local = "bahasa " + local  # "Bahasa Inggris": bare "Inggris" also means England
    if ui_language.split("_")[0] == "th" and not local.startswith("ภาษา"):
        local = "ภาษา" + local  # "ภาษาอังกฤษ": bare "อังกฤษ" also means England
    return local[:1].upper() + local[1:]


# Language levels from lowest to highest. "Native" counts as above C2.
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2", "Native"]
# Level words in the main languages, checked in this order (the more
# specific "upper-intermediate" before "intermediate").
_LEVEL_WORDS = [
    ("Native", [
        r"native(?: speaker)?", r"mother tongue", r"родно\w*", r"носител\w*", r"рідн\w*",
        r"ана тіл\w*", r"ona tili", r"muttersprach\w*", r"langue maternelle", r"lengua materna",
        r"nativ[oaă]?", r"l[ií]ngua materna", r"madrelingua", r"ana dil\w*", r"j[eę]zyk ojczysty",
        r"ojczyst\w*", r"bahasa ibu", r"(?:ال)?لغة (?:ال)?أم", r"मातृभाषा", "母语", "母語", "ネイティブ", "모국어",
        r"bilingual", r"она тили", r"ўзбек тили она тили",
        r"эне тил\w*", r"забони модар\w*", r"ana dili", r"ene dili", r"زبان مادری", r"bản ngữ", r"moedertaal",
        r"שפת אם",
        r"مادری(?: زبان)?", r"মাতৃভাষা", r"ภาษาแม่", r"เจ้าของภาษา", r"limb[ăa] matern[ăa]", r"matern[ăa]",
        r"μητρικ[ήη]", r"rodil[ýy] mluv[čc][íi]", r"mate[řr]sk[ýy] jazyk", r"mate[řr][šs]tin\w*",
        r"მშობლიურ\w*", r"մայրենի",
    ]),
    # LinkedIn's levels: Native or Bilingual / Full Professional / Professional Working /
    # Limited Working / Elementary proficiency.
    ("C2", [r"mastery", r"near[- ]native", r"в совершенстве", r"mukammal", r"мукаммал", r"досконал\w*", r"kamil"]),
    ("B2", [
        r"upper[- ]intermediate", r"выше средн\w*", r"вище середн\w*", r"professional working(?: proficiency)?",
        r"very good", r"очень хорош\w*", r"juda yaxshi", r"жуда яхши", r"جيد جد[اًا]+", r"sehr gut\w*",
        r"muy bien", r"tr[èe]s bon\w*", r"(?<!çok )iyi(?: derecede| seviye\w*)?",
        r"жакшы", r"yaxşı", r"gowy", r"خیلی خوب", r"rất tốt", r"zeer goed", r"טובה מאוד",
        r"بہت اچھ\w*", r"খুব ভালো", r"ดีมาก", r"foarte bin\w*", r"foarte bun\w*", r"πολ[ύυ] καλ\w*",
        r"velmi dobr\w*", r"ძალიან კარგ\w*", r"շատ լավ",
    ]),
    ("A2", [
        r"pre[- ]intermediate", r"ниже средн\w*", r"нижче середн\w*", r"elementary(?: proficiency)?",
        r"элементарн\w*", r"со словар\w*", r"lug['‘ʻ’]at (?:bilan|yordamida)", r"луғат (?:билан|[её]рдамида)",
        r"sơ cấp", r"בסיסית",
        r"m[íi]rn[ěe] pokro[čc]il\w*",
    ]),
    ("C1", [
        r"full professional(?: proficiency)?", r"excellent", r"отличн\w*", r"a['‘ʻ’]lo", r"аъло", r"ممتاز", r"çok iyi",
        r"fluent\w*", r"proficient", r"advanced", r"свободн\w*", r"продвинут\w*",
        r"вільн\w*", r"еркін", r"erkin", r"эркин", r"flie(?:ß|ss)end", r"verhandlungssicher", r"courant",
        r"fluid[oa]", r"fluente", r"avanzado", r"avançado", r"avanzato", r"akıcı", r"ileri(?: seviye)?",
        r"biegł\w*", r"lancar", r"fasih", r"بطلاقة", r"متقدم", r"धाराप्रवाह", "流利", "熟练", "精通",
        "ビジネスレベル", "流暢", "유창", "능통",
        r"озод", r"равон", r"әла", r"əla", r"sərbəst", r"روان", r"مسلط", r"پیشرفته", r"عالی",
        r"thành thạo", r"lưu loát", r"cao cấp", r"vloeiend", r"uitstekend", r"שוטפת", r"גבוהה",
        r"সাবলীল", r"คล่อง", r"ดีเยี่ยม", r"avansat\w*", r"excelent\w*", r"[άα]ριστ\w*", r"προχωρημ[έε]ν\w*",
        r"(?<!st[řr]edn[ěe] )pokro[čc]il\w*", r"v[ýy]born\w*", r"plynul\w*",
        r"თავისუფ\w*", r"შესანიშნავ\w*", r"ազատ", r"գերազանց",
    ]),
    ("B1", [
        r"limited working(?: proficiency)?", r"conversational", r"good", r"хорош\w*", r"yaxshi", r"яхши", r"جيد",
        r"intermediate", r"средн\w*", r"разговорн\w*", r"середн\w*", r"орта", r"o['‘ʻ’]rta", r"ўрта",
        r"mittelstufe", r"gute kenntnisse", r"interm[eé]di[aá]ri[oa]", r"intermédiaire", r"intermedio",
        r"orta(?: seviye)?", r"średnio\w*", r"menengah", r"متوسط", "中级", "中級", "日常会話", "중급",
        r"миена", r"орто", r"خوب", r"trung cấp", r"khá", r"tốt", r"gemiddeld", r"redelijk", r"goed", r"בינונית", r"טובה",
        r"اچھ\w*", r"درمیانی", r"ভালো", r"মাঝারি", r"ปานกลาง", r"intermediar\w*", r"mediu", r"bine",
        r"καλ[ήηάαόο]", r"μ[έε]τρι\w*", r"st[řr]edn[ěe] pokro[čc]il\w*", r"dobr[áaéeý]", r"dob[řr]e",
        r"კარგ\w*", r"საშუალო", r"լավ", r"միջին",
    ]),
    ("A1", [
        r"beginner", r"starter", r"basic", r"начальн\w*", r"базов\w*", r"notions", r"бошланғич",
        r"початков\w*", r"бастапқы", r"boshlang['‘ʻ’]ich", r"grundkenntniss\w*", r"anf[äa]nger\w*",
        r"d[ée]butant", r"b[áa]sico", r"principiante", r"elementare", r"başlangıç", r"temel",
        r"podstawow\w*", r"dasar", r"مبتدئ", r"أساسي", "初级", "初級", "基础", "초급",
        r"башталгыч", r"ибтидоӣ", r"başlanğıc", r"başlangyç", r"مبتدی", r"cơ bản", r"basiskennis", r"beginner",
        r"מתחילים",
        r"بنیادی", r"ابتدائی", r"প্রাথমিক", r"พื้นฐาน", r"[îi]ncep[ăa]tor\w*", r"de baz[ăa]",
        r"βασικ\w*", r"αρχ[άα]ρι\w*", r"za[čc][áa]te[čc]n\w*", r"z[áa]kladn\w*",
        r"საბაზისო", r"დამწყებ\w*", r"սկսնակ", r"բազային", r"հիմնական",
    ]),
]
# Letters of scripts that put spaces between words. A term must not touch
# one of these on either side; next to Chinese or Japanese characters it may.
_LETTER = r"[0-9A-Za-z_\u00C0-\u024F\u0370-\u03FF\u0400-\u052F\u0530-\u058F\u10A0-\u10FF\u1C90-\u1CBF\u1F00-\u1FFF+#]"
_CEFR = re.compile(rf"(?<!{_LETTER})([abcавс])\s?([12])\+?(?!{_LETTER})", re.IGNORECASE)
_CYRILLIC = {"а": "a", "в": "b", "с": "c"}
_SEGMENT = re.compile(r"[,;\n•·，、；،؛]")


def normalise(text: str) -> str:
    """Compare texts with ё written as е."""
    return text.replace("ё", "е").replace("Ё", "Е")


def find_level(text: str) -> str | None:
    """'B2', 'Native' etc. found in a short piece of text, or None."""
    text = normalise(text)
    m = _CEFR.search(text)
    if m:
        letter = m.group(1).lower()
        return _CYRILLIC.get(letter, letter).upper() + m.group(2)
    for level, pattern in _level_res():
        if pattern.search(text):
            return level
    return None


@lru_cache(maxsize=1)
def _level_res() -> list[tuple[str, re.Pattern]]:
    return [(level, _compile(words)) for level, words in _LEVEL_WORDS]


def level_rank(level: str | None) -> int:
    return LEVELS.index(level) if level in LEVELS else -1


_SPACED = re.compile(r"[a-zа-яіїєқңғүұһөәα-ωά-ώա-ֆა-ჰ]", re.IGNORECASE)


def _compile(patterns: list[str]) -> re.Pattern:
    """One regex for all patterns of a term, matching whole words only.

    Chinese, Japanese, Arabic, Hindi etc. are matched anywhere: they do not
    separate words the same way (or attach prefixes), so word edges do not work.
    """
    spaced = [p for p in patterns if _SPACED.search(p)]
    other = [p for p in patterns if not _SPACED.search(p)]
    parts = []
    if spaced:
        parts.append(rf"(?<!{_LETTER})(?:{'|'.join(spaced)})(?!{_LETTER})")
    if other:
        parts.append(f"(?:{'|'.join(other)})")
    return re.compile("|".join(parts), re.IGNORECASE)


def _plain(word: str) -> str:
    """A pattern for a word typed by HR (no regular expressions).

    In many languages a word changes its ending (погрузчик → на погрузчике,
    Gabelstapler → Gabelstaplern), so a word of 5+ letters also matches
    with up to 3 more letters at its end.
    """
    parts = []
    for part in normalise(word).split():
        pattern = re.escape(part)
        if len(part) >= 5 and part[-1].isalpha() and _SPACED.search(part):
            pattern += rf"{_LETTER}{{0,3}}"
        parts.append(pattern)
    return r"\s+".join(parts)


class Vocabulary:
    """The built-in dictionary plus HR's own skills."""

    def __init__(self, custom_skills: dict[str, list[str]] | None = None):
        patterns = {name: list(pats) for name, pats in SKILLS.items()}
        own: list[str] = []
        for name, synonyms in (custom_skills or {}).items():
            name = " ".join(str(name).split())
            if not name:
                continue
            existing = next((k for k in patterns if k.lower() == name.lower()), None)
            target = existing or name
            patterns.setdefault(target, [])
            patterns[target] += [_plain(w) for w in [name, *synonyms] if str(w).strip()]
            own.append(target)
        self.skills = {name: _compile(pats) for name, pats in patterns.items()}
        # HR's own skills come first when a typed word is turned into a skill name.
        self._skill_order = {name: self.skills[name] for name in [*own, *self.skills]}
        self.languages = {name: _compile(pats) for name, pats in LANGUAGES.items()}

    @property
    def skill_names(self) -> list[str]:
        return sorted(self.skills, key=str.lower)

    @property
    def language_names(self) -> list[str]:
        return list(self.languages)  # ordered by number of speakers

    # ---------------------------------------------------------- finding

    @staticmethod
    def _find(text: str, dictionary: dict[str, re.Pattern]) -> list[str]:
        text = normalise(text)
        return [name for name, rx in dictionary.items() if rx.search(text)]

    def find_skills(self, text: str) -> list[str]:
        return self._find(text, self.skills)

    def find_languages(self, text: str) -> list[tuple[str, str | None]]:
        """Languages with their level when one is written next to them.

        The text is cut at commas, semicolons and line breaks; a level in the
        same piece belongs to the languages in that piece ("English (B2),
        German - A2" gives English B2 and German A2).
        """
        found: dict[str, str | None] = {}
        for piece in _SEGMENT.split(normalise(text)):
            langs = self._find(piece, self.languages)
            if not langs:
                continue
            level = find_level(piece)
            for lang in langs:
                if lang not in found or level_rank(level) > level_rank(found[lang]):
                    found[lang] = level
        return list(found.items())

    # ---------------------------------------------------------- names

    def _canonical(self, value: str, dictionary: dict[str, re.Pattern]) -> str:
        text = " ".join(normalise(str(value)).split())
        if not text:
            return ""
        for name, rx in dictionary.items():
            if text.lower() == name.lower() or rx.fullmatch(text):
                return name
        found = self._find(text, dictionary)
        return found[0] if len(found) == 1 else " ".join(str(value).split())

    def canonical_skill(self, value: str) -> str:
        """'MS Excel' -> 'Excel'. Unknown skills are kept as typed."""
        return self._canonical(value, self._skill_order)

    def canonical_language(self, value: str) -> str:
        """'английский' -> 'English'. Unknown languages are kept as typed."""
        return self._canonical(value, self.languages)

    def parse_skills(self, value) -> list[str]:
        """'MS Excel, python3' -> ['Excel', 'Python'] (no duplicates)."""
        out: list[str] = []
        for item in split_list(value):
            name = self.canonical_skill(item)
            if name and name.lower() not in {o.lower() for o in out}:
                out.append(name)
        return out

    def parse_languages(self, value) -> list[tuple[str, str | None]]:
        """'English (B2), русский родной' -> [('English', 'B2'), ('Russian', 'Native')]."""
        out: dict[str, str | None] = {}
        for item in split_list(value):
            level = find_level(item)
            bare = _CEFR.sub(" ", normalise(item))
            for _, pattern in _level_res():
                bare = pattern.sub(" ", bare)
            bare = re.sub(r"[()\-–—:]", " ", bare)
            name = self.canonical_language(bare) if bare.strip() else ""
            if name and (name not in out or level_rank(level) > level_rank(out[name])):
                out[name] = level
        return list(out.items())


def split_list(value) -> list[str]:
    """'Python, SQL' -> ['Python', 'SQL']. Empty or missing gives []."""
    if value is None:
        return []
    if isinstance(value, float) and value != value:  # NaN
        return []
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    return [item.strip() for item in re.split(r"[,;\n，、；،؛]", str(value)) if item.strip()]


def format_languages(items: list[tuple[str, str | None]]) -> str:
    """[('English', 'B2'), ('German', None)] -> 'English (B2), German'."""
    return ", ".join(f"{name} ({level})" if level else name for name, level in items)


@lru_cache(maxsize=8)
def _cached(key: tuple) -> Vocabulary:
    return Vocabulary({name: list(syn) for name, syn in key})


def get_vocabulary(custom_skills: dict[str, list[str]] | None = None) -> Vocabulary:
    """A Vocabulary, reused while the custom skills stay the same."""
    key = tuple(sorted((k, tuple(v)) for k, v in (custom_skills or {}).items()))
    return _cached(key)
