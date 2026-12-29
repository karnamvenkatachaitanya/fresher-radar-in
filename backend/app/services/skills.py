"""Curated tech & career skill dictionary with synonym normalization."""

from __future__ import annotations

import re

# Canonical skill name -> regex aliases
SKILL_ALIASES: dict[str, list[str]] = {
    # Languages
    "Python": [r"python", r"python3"],
    "Java": [r"java"],
    "JavaScript": [r"javascript", r"js", r"es6"],
    "TypeScript": [r"typescript", r"ts"],
    "C++": [r"c\+\+", r"cpp"],
    "C": [r"(?<![a-z+#])c(?![a-z+#\.])"],
    "C#": [r"c#", r"csharp", r"\.net"],
    "Go": [r"golang", r"(?<!let's )(?<!to )\bgo\b(?= (?:developer|engineer|lang|programming|backend|api|services|microservices|routines))"],
    "Rust": [r"rust"],
    "Kotlin": [r"kotlin"],
    "Swift": [r"swift"],
    "Ruby": [r"ruby", r"rails", r"ruby on rails"],
    "PHP": [r"php", r"laravel"],
    "Scala": [r"scala"],
    "R": [r"\br\s+programming\b", r"\bpython(?:\s*(?:,|/|and|or)\s*)r\b"],
    "SQL": [r"sql", r"t-sql", r"pl/sql"],
    "HTML/CSS": [r"html", r"html5", r"css", r"css3"],
    "Bash/Shell": [r"bash", r"shell scripting", r"powershell", r"linux shell"],
    # Web & Mobile Frameworks
    "React": [r"react", r"reactjs", r"react\.js"],
    "Next.js": [r"next\.js", r"nextjs"],
    "Vue.js": [r"vue", r"vuejs", r"vue\.js"],
    "Angular": [r"angular", r"angularjs"],
    "Node.js": [r"node\.js", r"nodejs"],
    "Express": [r"express\.js", r"expressjs"],
    "Django": [r"django"],
    "Flask": [r"flask"],
    "FastAPI": [r"fastapi"],
    "Spring Boot": [r"spring boot", r"springframework", r"spring framework"],
    "GraphQL": [r"graphql"],
    "REST API": [r"rest api", r"restful", r"rest apis"],
    "Tailwind CSS": [r"tailwind", r"tailwindcss"],
    "React Native": [r"react native"],
    "Flutter": [r"flutter", r"dart"],
    "Android": [r"android"],
    "iOS": [r"ios"],
    # Databases
    "PostgreSQL": [r"postgres", r"postgresql"],
    "MySQL": [r"mysql"],
    "MongoDB": [r"mongodb", r"mongo"],
    "Redis": [r"redis"],
    "Elasticsearch": [r"elasticsearch", r"elastic search"],
    "DynamoDB": [r"dynamodb"],
    "Firebase": [r"firebase", r"firestore"],
    "Cassandra": [r"cassandra"],
    "Snowflake": [r"snowflake"],
    "BigQuery": [r"bigquery"],
    # Cloud & DevOps
    "AWS": [r"aws", r"amazon web services", r"ec2", r"s3", r"lambda"],
    "Azure": [r"azure"],
    "GCP": [r"gcp", r"google cloud"],
    "Docker": [r"docker"],
    "Kubernetes": [r"kubernetes", r"k8s"],
    "Terraform": [r"terraform"],
    "CI/CD": [r"ci/cd", r"cicd", r"github actions", r"jenkins", r"gitlab ci"],
    "Linux": [r"linux", r"unix"],
    "Git": [r"git", r"github", r"gitlab"],
    "Nginx": [r"nginx"],
    "Prometheus": [r"prometheus", r"grafana"],
    "Kafka": [r"kafka", r"apache kafka"],
    "RabbitMQ": [r"rabbitmq"],
    # Data & AI/ML
    "Machine Learning": [r"machine learning", r"\bml\b"],
    "Deep Learning": [r"deep learning", r"neural network"],
    "NLP": [r"nlp", r"natural language processing"],
    "LLMs / GenAI": [r"llm", r"llms", r"genai", r"generative ai", r"langchain", r"rag", r"openai api", r"hugging face"],
    "Computer Vision": [r"computer vision", r"opencv"],
    "PyTorch": [r"pytorch"],
    "TensorFlow": [r"tensorflow", r"keras"],
    "Scikit-learn": [r"scikit-learn", r"sklearn"],
    "Pandas": [r"pandas"],
    "NumPy": [r"numpy"],
    "Spark": [r"pyspark", r"apache spark", r"\bspark\b"],
    "Airflow": [r"airflow", r"apache airflow"],
    "dbt": [r"\bdbt\b"],
    "Power BI": [r"power bi", r"powerbi"],
    "Tableau": [r"tableau"],
    "Excel": [r"excel", r"vlookup", r"pivot table"],
    "Statistics": [r"statistics", r"statistical modeling", r"probability"],
    # CS Fundamentals
    "DSA": [r"dsa", r"data structures", r"algorithms", r"problem solving", r"competitive programming"],
    "System Design": [r"system design", r"distributed systems", r"microservices", r"high-level design", r"hld", r"lld"],
    "OOP": [r"oop", r"object oriented", r"object-oriented"],
    "DBMS": [r"dbms", r"database management"],
    "OS": [r"operating systems", r"multithreading", r"concurrency"],
    "Networking": [r"tcp/ip", r"http", r"networking", r"dns", r"sockets"],
    # Security & QA
    "Cybersecurity": [r"cybersecurity", r"cyber security", r"owasp", r"infosec", r"appsec", r"siem"],
    "Penetration Testing": [r"penetration testing", r"pentesting", r"burp suite", r"vapt"],
    "Selenium": [r"selenium"],
    "Playwright": [r"playwright"],
    "Cypress": [r"cypress"],
    "JUnit / Pytest": [r"junit", r"pytest", r"unit testing"],
    # Hardware / VLSI / Embedded
    "Embedded C": [r"embedded c", r"microcontroller", r"arm cortex", r"stm32", r"rtos"],
    "Verilog / SystemVerilog": [r"verilog", r"systemverilog", r"vhdl", r"rtl"],
    "VLSI / FPGA": [r"vlsi", r"fpga", r"asic"],
    "MATLAB": [r"matlab", r"simulink"],
    "AutoCAD / SolidWorks": [r"autocad", r"solidworks", r"catia"],
    # Product / Design
    "Figma": [r"figma"],
    "UI/UX": [r"ui/ux", r"user research", r"wireframing", r"prototyping"],
    "Product Management": [r"product management", r"prd", r"roadmapping", r"a/b testing"],
    "Jira / Agile": [r"jira", r"agile", r"scrum"],
}

_COMPILED_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        skill,
        re.compile(
            r"(?<![a-zA-Z0-9_])(?:" + "|".join(patterns) + r")(?![a-zA-Z0-9_])",
            re.IGNORECASE,
        ),
    )
    for skill, patterns in SKILL_ALIASES.items()
]

ALL_SKILLS: list[str] = sorted(SKILL_ALIASES.keys())


def extract_skills(text: str | None) -> list[str]:
    """Extract canonical normalized skills present in any JD or resume text."""
    if not text:
        return []
    found: list[str] = []
    for skill, pattern in _COMPILED_PATTERNS:
        if pattern.search(text):
            found.append(skill)
    return found


def normalize_skill_list(raw_skills: list[str]) -> list[str]:
    """Normalize user-entered or seed skill strings into canonical names."""
    seen: set[str] = set()
    result: list[str] = []
    lookup = {s.lower(): s for s in SKILL_ALIASES}
    for s in raw_skills:
        cleaned = s.strip()
        if not cleaned:
            continue
        low = cleaned.lower()
        if low in lookup:
            canon = lookup[low]
        else:
            matched = extract_skills(cleaned)
            canon = matched[0] if matched else cleaned
        if canon.lower() not in seen:
            seen.add(canon.lower())
            result.append(canon)
    return result
