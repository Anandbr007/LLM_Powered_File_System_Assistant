"""Generate 8 dummy resumes (PDF, DOCX, TXT) into ./resumes. All data is fictional."""
from pathlib import Path

OUT = Path(__file__).parent / "resumes"

RESUMES = [
    ("john_doe", "pdf", "John Doe", "Senior Python Developer", "Pune, India",
     "Backend engineer with 7 years of Python experience building REST APIs and data pipelines.",
     ["Python", "Django", "FastAPI", "PostgreSQL", "Docker", "AWS"],
     [("Senior Python Developer, Acme Tech (2020-Present)", "Led a team of 5 building microservices in Python and FastAPI; cut API latency by 40%."),
      ("Software Engineer, DataWorks (2017-2020)", "Built ETL pipelines with Python and Airflow processing 2M records daily.")],
     "B.Tech Computer Science, 2017"),
    ("priya_sharma", "docx", "Priya Sharma", "Data Scientist", "Bengaluru, India",
     "Data scientist with 5 years of experience in machine learning and NLP, working mostly in Python.",
     ["Python", "pandas", "scikit-learn", "PyTorch", "SQL", "Tableau"],
     [("Data Scientist, InsightAI (2021-Present)", "Developed churn prediction models in Python, improving retention by 12%."),
      ("Analyst, FinServe (2019-2021)", "Automated reporting with SQL and pandas.")],
     "M.Sc. Statistics, 2019"),
    ("michael_chen", "txt", "Michael Chen", "Java Backend Engineer", "Singapore",
     "Java engineer with 9 years of experience designing high-throughput enterprise systems.",
     ["Java", "Spring Boot", "Kafka", "MySQL", "Kubernetes"],
     [("Lead Engineer, BankTech (2018-Present)", "Designed payment services in Java and Spring Boot handling 5k TPS."),
      ("Developer, RetailCo (2014-2018)", "Maintained Java order management modules.")],
     "B.Eng Software Engineering, 2014"),
    ("aisha_khan", "pdf", "Aisha Khan", "Frontend Developer", "Hyderabad, India",
     "Frontend developer with 4 years of experience creating accessible React applications.",
     ["JavaScript", "TypeScript", "React", "CSS", "Jest"],
     [("Frontend Developer, PixelWorks (2022-Present)", "Built a React design system used by 6 product teams."),
      ("Junior Developer, WebStudio (2020-2022)", "Delivered responsive marketing sites; basic Python scripting for build tasks.")],
     "B.Sc. Computer Science, 2020"),
    ("carlos_rivera", "docx", "Carlos Rivera", "DevOps Engineer", "Madrid, Spain",
     "DevOps engineer with 6 years of experience in CI/CD, cloud infrastructure and observability.",
     ["Terraform", "Kubernetes", "AWS", "Jenkins", "Python", "Bash"],
     [("DevOps Engineer, CloudNine (2019-Present)", "Automated infrastructure with Terraform; wrote Python tooling for deployment checks."),
      ("SysAdmin, HostPro (2016-2019)", "Managed Linux servers and monitoring.")],
     "B.Eng Telecommunications, 2016"),
    ("emma_wilson", "txt", "Emma Wilson", "Product Manager", "London, UK",
     "Product manager with 8 years of experience shipping B2B SaaS products from discovery to launch.",
     ["Roadmapping", "SQL", "Agile", "User Research", "Jira"],
     [("Senior Product Manager, SaaSly (2019-Present)", "Owned a product line with 40k users; grew ARR by 30%."),
      ("Business Analyst, ConsultCo (2015-2019)", "Gathered requirements and wrote specifications.")],
     "MBA, 2015"),
    ("rahul_mehta", "pdf", "Rahul Mehta", "Machine Learning Engineer", "Chennai, India",
     "ML engineer with 3 years of experience deploying deep learning models to production using Python.",
     ["Python", "TensorFlow", "MLflow", "Docker", "GCP"],
     [("ML Engineer, VisionLabs (2022-Present)", "Deployed computer vision models with Python and TensorFlow Serving."),
      ("Intern, AI Startup (2021-2022)", "Prepared training datasets and evaluation scripts.")],
     "B.Tech Electronics, 2021"),
    ("sara_ali", "docx", "Sara Ali", "QA Automation Engineer", "Dubai, UAE",
     "QA engineer with 5 years of experience in test automation for web and mobile applications.",
     ["Selenium", "Cypress", "Java", "Postman", "CI/CD"],
     [("QA Automation Engineer, ShopFast (2020-Present)", "Built a Selenium and Java regression suite covering 800 test cases."),
      ("Manual Tester, AppTest (2018-2020)", "Executed and documented functional test plans.")],
     "B.Sc. Information Technology, 2018"),
]

def txt_lines(r):
    _, _, name, title, loc, summary, skills, jobs, edu = r
    yield name; yield title; yield f"{loc} | {name.lower().replace(' ', '.')}@example.com"; yield ""
    yield "SUMMARY"; yield summary; yield ""
    yield "SKILLS"; yield ", ".join(skills); yield ""
    yield "EXPERIENCE"
    for head, body in jobs:
        yield head; yield f"- {body}"
    yield ""; yield "EDUCATION"; yield edu

def make_pdf(r, path):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(str(path), pagesize=A4)
    y = 800
    for i, line in enumerate(txt_lines(r)):
        c.setFont("Helvetica-Bold" if i < 2 or line.isupper() else "Helvetica", 14 if i == 0 else 10)
        c.drawString(50, y, line); y -= 16
    c.save()

def make_docx(r, path):
    import docx
    d = docx.Document()
    lines = list(txt_lines(r))
    d.add_heading(lines[0], 0); d.add_paragraph(lines[1])
    for line in lines[2:]:
        if line.isupper(): d.add_heading(line.title(), 2)
        elif line: d.add_paragraph(line)

    d.save(str(path))

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for r in RESUMES:
        path = OUT / f"resume_{r[0]}.{r[1]}"
        if r[1] == "pdf": make_pdf(r, path)
        elif r[1] == "docx": make_docx(r, path)
        else: path.write_text("\n".join(txt_lines(r)), encoding="utf-8")
        print("created", path.name)
