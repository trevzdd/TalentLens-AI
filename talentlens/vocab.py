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
    "ky", "tg", "az", "tk", "fa", "vi", "nl", "he",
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
    return local[:1].upper() + local[1:]


# Language levels from lowest to highest. "Native" counts as above C2.
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2", "Native"]
# Level words in the main languages, checked in this order (the more
# specific "upper-intermediate" before "intermediate").
_LEVEL_WORDS = [
    ("Native", [
        r"native(?: speaker)?", r"mother tongue", r"родно\w*", r"носител\w*", r"рідн\w*",
        r"ана тіл\w*", r"ona tili", r"muttersprach\w*", r"langue maternelle", r"lengua materna",
        r"nativ[oa]", r"l[ií]ngua materna", r"madrelingua", r"ana dil\w*", r"j[eę]zyk ojczysty",
        r"ojczyst\w*", r"bahasa ibu", r"(?:ال)?لغة (?:ال)?أم", r"मातृभाषा", "母语", "母語", "ネイティブ", "모국어",
        r"bilingual", r"она тили", r"ўзбек тили она тили",
        r"эне тил\w*", r"забони модар\w*", r"ana dili", r"ene dili", r"زبان مادری", r"bản ngữ", r"moedertaal",
        r"שפת אם",
    ]),
    # LinkedIn's levels: Native or Bilingual / Full Professional / Professional Working /
    # Limited Working / Elementary proficiency.
    ("C2", [r"mastery", r"near[- ]native", r"в совершенстве", r"mukammal", r"мукаммал", r"досконал\w*", r"kamil"]),
    ("B2", [
        r"upper[- ]intermediate", r"выше средн\w*", r"вище середн\w*", r"professional working(?: proficiency)?",
        r"very good", r"очень хорош\w*", r"juda yaxshi", r"жуда яхши", r"جيد جد[اًا]+", r"sehr gut\w*",
        r"muy bien", r"tr[èe]s bon\w*", r"(?<!çok )iyi(?: derecede| seviye\w*)?",
        r"жакшы", r"yaxşı", r"gowy", r"خیلی خوب", r"rất tốt", r"zeer goed", r"טובה מאוד",
    ]),
    ("A2", [
        r"pre[- ]intermediate", r"ниже средн\w*", r"нижче середн\w*", r"elementary(?: proficiency)?",
        r"элементарн\w*", r"со словар\w*", r"lug['‘ʻ’]at (?:bilan|yordamida)", r"луғат (?:билан|[её]рдамида)",
        r"sơ cấp", r"בסיסית",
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
    ]),
    ("B1", [
        r"limited working(?: proficiency)?", r"conversational", r"good", r"хорош\w*", r"yaxshi", r"яхши", r"جيد",
        r"intermediate", r"средн\w*", r"разговорн\w*", r"середн\w*", r"орта", r"o['‘ʻ’]rta", r"ўрта",
        r"mittelstufe", r"gute kenntnisse", r"interm[eé]di[aá]ri[oa]", r"intermédiaire", r"intermedio",
        r"orta(?: seviye)?", r"średnio\w*", r"menengah", r"متوسط", "中级", "中級", "日常会話", "중급",
        r"миена", r"орто", r"خوب", r"trung cấp", r"khá", r"tốt", r"gemiddeld", r"redelijk", r"goed", r"בינונית", r"טובה",
    ]),
    ("A1", [
        r"beginner", r"starter", r"basic", r"начальн\w*", r"базов\w*", r"notions", r"бошланғич",
        r"початков\w*", r"бастапқы", r"boshlang['‘ʻ’]ich", r"grundkenntniss\w*", r"anf[äa]nger\w*",
        r"d[ée]butant", r"b[áa]sico", r"principiante", r"elementare", r"başlangıç", r"temel",
        r"podstawow\w*", r"dasar", r"مبتدئ", r"أساسي", "初级", "初級", "基础", "초급",
        r"башталгыч", r"ибтидоӣ", r"başlanğıc", r"başlangyç", r"مبتدی", r"cơ bản", r"basiskennis", r"beginner",
        r"מתחילים",
    ]),
]
# Letters of scripts that put spaces between words. A term must not touch
# one of these on either side; next to Chinese or Japanese characters it may.
_LETTER = r"[0-9A-Za-z_\u00C0-\u024F\u0370-\u03FF\u0400-\u052F+#]"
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


_SPACED = re.compile(r"[a-zа-яіїєқңғүұһөә]", re.IGNORECASE)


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
        for name, synonyms in (custom_skills or {}).items():
            name = " ".join(str(name).split())
            if not name:
                continue
            existing = next((k for k in patterns if k.lower() == name.lower()), None)
            target = existing or name
            patterns.setdefault(target, [])
            patterns[target] += [_plain(w) for w in [name, *synonyms] if str(w).strip()]
        self.skills = {name: _compile(pats) for name, pats in patterns.items()}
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
        return self._canonical(value, self.skills)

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
