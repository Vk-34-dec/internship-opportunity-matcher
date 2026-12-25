-- =============================================================================
-- INTERNSHIP OPPORTUNITY MATCHER — Three-Role Sample Seed Data
-- Demo Student Login  : vignesh@student.edu       / Student@123
-- Demo Admin Login    : admin@matcher.edu         / Admin@123
-- Demo Company Login  : recruiter@google-demo.edu / Company@123 (Approved)
-- Pending Company     : hr@novatech-demo.edu      / Company@123 (Pending)
-- =============================================================================

USE internship_matcher;

-- Admins
INSERT INTO admins (full_name, email, password_hash, role) VALUES
('Dr. Priya Nair', 'admin@matcher.edu',
 'pbkdf2:sha256:600000$AdmSalt2026Matcher$9c2310058e16ace36309ead0730b5cd907a6c8b28080d77538aec7aafac4a564',
 'Super Admin');

-- Students
INSERT INTO users (full_name, email, password_hash, role, phone, status, created_at) VALUES
('Vignesh S', 'vignesh@student.edu',
 'pbkdf2:sha256:600000$StuSalt2026Matcher$542eede858598565dcd92623149b484c16afba4531a0c7c41692c6123982df66',
 'student', '+91 98765 43210', 'active', DATE_SUB(NOW(), INTERVAL 120 DAY)),
('Ananya Krishnan', 'ananya@student.edu',
 'pbkdf2:sha256:600000$StuSalt2026Matcher$542eede858598565dcd92623149b484c16afba4531a0c7c41692c6123982df66',
 'student', '+91 98765 11122', 'active', DATE_SUB(NOW(), INTERVAL 95 DAY)),
('Rahul Verma', 'rahul@student.edu',
 'pbkdf2:sha256:600000$StuSalt2026Matcher$542eede858598565dcd92623149b484c16afba4531a0c7c41692c6123982df66',
 'student', '+91 99887 22334', 'active', DATE_SUB(NOW(), INTERVAL 70 DAY)),
('Meera Sundaram', 'meera@student.edu',
 'pbkdf2:sha256:600000$StuSalt2026Matcher$542eede858598565dcd92623149b484c16afba4531a0c7c41692c6123982df66',
 'student', '+91 97654 33445', 'active', DATE_SUB(NOW(), INTERVAL 45 DAY)),
('Karthik Raj', 'karthik@student.edu',
 'pbkdf2:sha256:600000$StuSalt2026Matcher$542eede858598565dcd92623149b484c16afba4531a0c7c41692c6123982df66',
 'student', '+91 96543 44556', 'active', DATE_SUB(NOW(), INTERVAL 22 DAY)),
('Divya Bharathi', 'divya@student.edu',
 'pbkdf2:sha256:600000$StuSalt2026Matcher$542eede858598565dcd92623149b484c16afba4531a0c7c41692c6123982df66',
 'student', '+91 95432 55667', 'inactive', DATE_SUB(NOW(), INTERVAL 6 DAY));

-- Student Profiles
INSERT INTO student_profiles
    (user_id, college_name, department, degree, graduation_year, cgpa, bio, interests, preferred_domains, preferred_location, linkedin_url, github_url)
VALUES
(1, 'VSB Engineering College, Karur', 'Computer Science', 'B.Sc Computer Science', 2027, 8.92,
 'Passionate B.Sc Computer Science student focused on full-stack web engineering, Python APIs, and intelligent recommendation systems.',
 'Web Development, AI & ML, Cloud Computing', 'Software Development, Full Stack Development, Cloud Computing', 'Remote',
 'https://linkedin.com/in/vignesh-s-cs', 'https://github.com/vignesh-cs'),
(2, 'PSG College of Technology, Coimbatore', 'Data Science', 'B.Sc Data Science', 2026, 9.15,
 'Aspiring machine learning engineer with hands-on experience building predictive analytics dashboards.',
 'Data Science, Artificial Intelligence, Deep Learning', 'AI & ML, Data Science', 'Bengaluru',
 'https://linkedin.com/in/ananya-krishnan', 'https://github.com/ananya-ml'),
(3, 'VIT University, Vellore', 'Computer Science', 'B.Tech CSE', 2026, 8.40,
 'Cloud-native developer enthusiastic about containerization, AWS infrastructure, and DevOps pipelines.',
 'Cloud Computing, DevOps, Cybersecurity', 'Cloud Computing, Cybersecurity', 'Hyderabad',
 'https://linkedin.com/in/rahul-verma-dev', 'https://github.com/rahul-cloud'),
(4, 'Stella Maris College, Chennai', 'Computer Applications', 'BCA', 2027, 8.75,
 'Creative UI/UX designer and frontend developer crafting accessible web interfaces.',
 'UI/UX Design, Frontend Development, Mobile Apps', 'UI/UX Design, Full Stack Development', 'Chennai',
 'https://linkedin.com/in/meera-sundaram', 'https://github.com/meera-ui'),
(5, 'Madras Christian College, Chennai', 'Information Technology', 'B.Sc IT', 2027, 8.10,
 'Backend enthusiast exploring REST APIs, database optimization, and scalable Java & Python systems.',
 'Software Development, Backend Systems, Databases', 'Software Development, Full Stack Development', 'Remote',
 NULL, 'https://github.com/karthik-raj'),
(6, 'Loyola College, Chennai', 'Computer Science', 'B.Sc Computer Science', 2028, 7.95,
 'Second-year CS undergraduate excited to learn mobile app development and web fundamentals.',
 'Mobile Development, Web Development', 'Mobile Development', 'Remote', NULL, NULL);

-- Companies (Internship Owners / Recruiters)
INSERT INTO companies
    (company_name, email, password_hash, contact_person, phone, website, address, description, company_logo, verification_status, account_status, verified_by, verified_at, created_at)
VALUES
('Google', 'recruiter@google-demo.edu',
 'pbkdf2:sha256:600000$PQn4xiOKOtjfYu5K$b96ea7c99e93acaaeffff9732c911b9330de59b22fe7174504cd2245af745cfa',
 'Arjun Menon', '+91 80 6721 8000', 'https://careers.google.com', 'RMZ Infinity, Old Madras Rd, Bengaluru',
 'Global leader in cloud, search, AI systems, and scalable web engineering mentoring university talent.',
 '/static/images/companies/google.svg', 'approved', 'active', 1, DATE_SUB(NOW(), INTERVAL 60 DAY), DATE_SUB(NOW(), INTERVAL 65 DAY)),

('Microsoft', 'talent@microsoft-demo.edu',
 'pbkdf2:sha256:600000$PQn4xiOKOtjfYu5K$b96ea7c99e93acaaeffff9732c911b9330de59b22fe7174504cd2245af745cfa',
 'Kavya Subramanian', '+91 80 4111 4000', 'https://careers.microsoft.com', 'Prestige Ferns Galaxy, Bengaluru',
 'Empowering developers worldwide through Azure, React/TypeScript tools, and intelligent productivity apps.',
 '/static/images/companies/microsoft.svg', 'approved', 'active', 1, DATE_SUB(NOW(), INTERVAL 55 DAY), DATE_SUB(NOW(), INTERVAL 58 DAY)),

('Zoho', 'careers@zoho-demo.edu',
 'pbkdf2:sha256:600000$PQn4xiOKOtjfYu5K$b96ea7c99e93acaaeffff9732c911b9330de59b22fe7174504cd2245af745cfa',
 'Senthil Kumar', '+91 44 7181 7070', 'https://careers.zohocorp.com', 'Estancia IT Park, Guduvanchery, Chennai',
 'Proudly built-in-India SaaS powerhouse developing 55+ business apps across cloud, CRM, and analytics.',
 '/static/images/companies/zoho.svg', 'approved', 'active', 1, DATE_SUB(NOW(), INTERVAL 40 DAY), DATE_SUB(NOW(), INTERVAL 44 DAY)),

('Amazon', 'university@amazon-demo.edu',
 'pbkdf2:sha256:600000$PQn4xiOKOtjfYu5K$b96ea7c99e93acaaeffff9732c911b9330de59b22fe7174504cd2245af745cfa',
 'Rohan Kulkarni', '+91 40 6769 3000', 'https://amazon.jobs', 'Financial District, Gachibowli, Hyderabad',
 'Cloud infrastructure and distributed commerce innovator hiring ambitious student engineers.',
 '/static/images/companies/amazon.svg', 'approved', 'active', 1, DATE_SUB(NOW(), INTERVAL 35 DAY), DATE_SUB(NOW(), INTERVAL 38 DAY)),

('NovaTech AI Labs', 'hr@novatech-demo.edu',
 'pbkdf2:sha256:600000$PQn4xiOKOtjfYu5K$b96ea7c99e93acaaeffff9732c911b9330de59b22fe7174504cd2245af745cfa',
 'Deepika Rao', '+91 98401 22449', 'https://novatech-ai.example.com', 'Tidel Park, Taramani, Chennai',
 'Emerging applied AI startup building student resume intelligence and EdTech analytics tools. Awaiting admin verification.',
 '/static/images/favicon.svg', 'pending', 'active', NULL, NULL, DATE_SUB(NOW(), INTERVAL 2 DAY));

-- Skills Catalog (31 skills)
INSERT INTO skills (name, category) VALUES
('Python', 'Programming'), ('Java', 'Programming'), ('C++', 'Programming'),
('JavaScript', 'Web'), ('TypeScript', 'Web'), ('HTML', 'Web'), ('CSS', 'Web'),
('Bootstrap', 'Web'), ('React', 'Web'), ('Node.js', 'Web'), ('Flask', 'Web'),
('Django', 'Web'), ('MySQL', 'Database'), ('PostgreSQL', 'Database'),
('MongoDB', 'Database'), ('SQL', 'Database'), ('Machine Learning', 'AI/ML'),
('Deep Learning', 'AI/ML'), ('TensorFlow', 'AI/ML'), ('Pandas', 'Data'),
('Power BI', 'Data'), ('AWS', 'Cloud'), ('Docker', 'Cloud'), ('Kubernetes', 'Cloud'),
('Git', 'Tools'), ('REST API', 'Web'), ('Figma', 'Design'), ('UI/UX Design', 'Design'),
('Flutter', 'Mobile'), ('Cybersecurity', 'Security'), ('Linux', 'Security');

-- Student Skills
INSERT INTO student_skills (user_id, skill_id, proficiency)
SELECT 1, id, 'Intermediate' FROM skills WHERE name IN ('Python','HTML','CSS','JavaScript','React','MySQL','Flask','Bootstrap','Git','REST API');
INSERT INTO student_skills (user_id, skill_id, proficiency)
SELECT 2, id, 'Intermediate' FROM skills WHERE name IN ('Python','Machine Learning','Pandas','SQL','Deep Learning','TensorFlow','Power BI','MySQL','Git');
INSERT INTO student_skills (user_id, skill_id, proficiency)
SELECT 3, id, 'Intermediate' FROM skills WHERE name IN ('AWS','Docker','Linux','Kubernetes','Python','Cybersecurity','Git','SQL');
INSERT INTO student_skills (user_id, skill_id, proficiency)
SELECT 4, id, 'Intermediate' FROM skills WHERE name IN ('Figma','UI/UX Design','HTML','CSS','JavaScript','React','Bootstrap','Flutter');
INSERT INTO student_skills (user_id, skill_id, proficiency)
SELECT 5, id, 'Intermediate' FROM skills WHERE name IN ('Java','Python','MySQL','PostgreSQL','REST API','Git','Node.js','MongoDB');
INSERT INTO student_skills (user_id, skill_id, proficiency)
SELECT 6, id, 'Beginner' FROM skills WHERE name IN ('HTML','CSS','Flutter','JavaScript');

-- Internships (12 approved + 1 pending + 1 correction_requested for complete Admin demo)
INSERT INTO internships
    (company_id, title, company_name, company_logo, banner_image, domain, location, work_mode, duration,
     stipend_min, stipend_max, stipend_display, description, responsibilities, eligibility, min_cgpa,
     application_deadline, openings, is_active, approval_status, admin_feedback, reviewed_by, reviewed_at, created_by)
VALUES
(1, 'Google Summer Software Internship', 'Google', '/static/images/companies/google.svg', '/static/images/companies/campus-1.jpg',
 'Software Development', 'Remote', 'Remote', '3 Months', 45000, 60000, '₹45,000 - ₹60,000 / mo',
 'Work directly with Google engineering mentors to design, build, and test scalable web services and developer tooling.',
 'Collaborate on Python & JavaScript services\nBuild clean REST APIs\nParticipate in code reviews',
 'Pursuing B.Sc CS / B.Tech / BCA (2026–2028 graduates).', 7.50, DATE_ADD(CURDATE(), INTERVAL 45 DAY), 10, 1, 'approved', 'Verified company & complete job details.', 1, NOW(), 1),

(2, 'Microsoft Full Stack Developer Intern', 'Microsoft', '/static/images/companies/microsoft.svg', '/static/images/companies/campus-2.jpg',
 'Full Stack Development', 'Bengaluru', 'Hybrid', '6 Months', 40000, 50000, '₹40,000 - ₹50,000 / mo',
 'Craft responsive React & TypeScript interfaces paired with resilient Python/Node.js backend microservices.',
 'Develop interactive dashboard components in React\nOptimize SQL queries and API response times',
 'CS / IT students with at least 1 full-stack project.', 7.50, DATE_ADD(CURDATE(), INTERVAL 60 DAY), 8, 1, 'approved', 'Approved for publication.', 1, NOW(), 1),

(4, 'Amazon Cloud Computing Intern', 'Amazon', '/static/images/companies/amazon.svg', '/static/images/companies/campus-3.jpg',
 'Cloud Computing', 'Hyderabad', 'Remote', '6 Months', 35000, 48000, '₹35,000 - ₹48,000 / mo',
 'Automate cloud infrastructure, build serverless monitoring tools, and learn distributed systems.',
 'Deploy containerized Python apps using Docker\nConfigure cloud monitoring pipelines',
 'Undergraduate CS/IT students comfortable with Linux and Python.', 7.00, DATE_ADD(CURDATE(), INTERVAL 50 DAY), 12, 1, 'approved', 'Approved for publication.', 1, NOW(), 1),

(NULL, 'Meta Frontend Engineering Intern', 'Meta', '/static/images/companies/meta.svg', '/static/images/companies/campus-2.jpg',
 'Full Stack Development', 'Remote', 'Remote', '3 Months', 50000, 65000, '₹50,000 - ₹65,000 / mo',
 'Craft ultra-fast, accessible component libraries and real-time social web experiences.',
 'Implement responsive UI patterns using React & CSS\nImprove Core Web Vitals',
 'Strong command of HTML, CSS, JavaScript, and React.', 7.50, DATE_ADD(CURDATE(), INTERVAL 35 DAY), 6, 1, 'approved', NULL, 1, NOW(), 1),

(NULL, 'IBM AI & Machine Learning Intern', 'IBM', '/static/images/companies/ibm.svg', '/static/images/companies/campus-3.jpg',
 'AI & ML', 'Bengaluru', 'Hybrid', '4 Months', 28000, 38000, '₹28,000 - ₹38,000 / mo',
 'Design recommendation pipelines, evaluate NLP models, and deploy ML prototypes using Python and TensorFlow.',
 'Preprocess datasets with Pandas\nServe inference endpoints via Flask APIs',
 'B.Sc CS / Data Science / B.Tech students.', 7.80, DATE_ADD(CURDATE(), INTERVAL 55 DAY), 7, 1, 'approved', NULL, 1, NOW(), 1),

(NULL, 'Adobe UI/UX & Product Design Intern', 'Adobe', '/static/images/companies/adobe.svg', '/static/images/companies/campus-1.jpg',
 'UI/UX Design', 'Noida', 'Hybrid', '3 Months', 35000, 45000, '₹35,000 - ₹45,000 / mo',
 'Translate user research into crisp Figma prototypes and frontend micro-interactions.',
 'Create wireframes and design systems\nCollaborate with frontend devs',
 'Portfolio showcasing 2+ web/mobile UI case studies.', 7.00, DATE_ADD(CURDATE(), INTERVAL 40 DAY), 5, 1, 'approved', NULL, 1, NOW(), 1),

(3, 'Zoho Python Backend Intern', 'Zoho', '/static/images/companies/zoho.svg', '/static/images/companies/campus-1.jpg',
 'Software Development', 'Chennai', 'On-site', '6 Months', 20000, 30000, '₹20,000 - ₹30,000 / mo',
 'Build rock-solid SaaS modules and high-throughput database queries powering Zoho apps.',
 'Develop backend features in Python and Flask/Django\nDesign normalized MySQL schemas',
 'Open to B.Sc CS, BCA, and B.Tech students.', 7.00, DATE_ADD(CURDATE(), INTERVAL 30 DAY), 15, 1, 'approved', 'Approved.', 1, NOW(), 1),

(NULL, 'Infosys Data Analytics Intern', 'Infosys', '/static/images/companies/infosys.svg', '/static/images/companies/campus-2.jpg',
 'Data Science', 'Mysuru', 'On-site', '3 Months', 18000, 25000, '₹18,000 - ₹25,000 / mo',
 'Transform raw telemetry into executive Power BI dashboards and automated SQL pipelines.',
 'Write SQL aggregations\nPublish Power BI reports',
 'B.Sc CS / Data Science / BCA undergraduates.', 6.50, DATE_ADD(CURDATE(), INTERVAL 70 DAY), 20, 1, 'approved', NULL, 1, NOW(), 1),

(NULL, 'TCS Cybersecurity Analyst Intern', 'TCS', '/static/images/companies/tcs.svg', '/static/images/companies/campus-3.jpg',
 'Cybersecurity', 'Mumbai', 'Hybrid', '4 Months', 22000, 30000, '₹22,000 - ₹30,000 / mo',
 'Support enterprise security audits, vulnerability scans, and Linux log monitoring.',
 'Assist in OWASP web vulnerability scans\nAutomate log checks in Python',
 'CS / IT students interested in security and Linux.', 7.00, DATE_ADD(CURDATE(), INTERVAL 42 DAY), 10, 1, 'approved', NULL, 1, NOW(), 1),

(NULL, 'Flipkart Full Stack Web Intern', 'Flipkart', '/static/images/companies/flipkart.svg', '/static/images/companies/campus-2.jpg',
 'Full Stack Development', 'Bengaluru', 'Hybrid', '6 Months', 35000, 50000, '₹35,000 - ₹50,000 / mo',
 'Build high-conversion catalog pages and merchant portals serving millions of shoppers.',
 'Build modular React views\nExpose scalable Node.js & REST APIs',
 'CS / IT undergraduates with strong JS and React skills.', 7.50, DATE_ADD(CURDATE(), INTERVAL 28 DAY), 6, 1, 'approved', NULL, 1, NOW(), 1),

(NULL, 'Deloitte Business Intelligence Intern', 'Deloitte', '/static/images/companies/deloitte.svg', '/static/images/companies/campus-1.jpg',
 'Data Science', 'Hyderabad', 'Remote', '3 Months', 25000, 32000, '₹25,000 - ₹32,000 / mo',
 'Automate client reporting workflows and build crisp executive visualizations.',
 'Model KPIs in SQL and Python\nBuild Power BI dashboards',
 'B.Sc CS / Data Science / Analytics students.', 7.20, DATE_ADD(CURDATE(), INTERVAL 65 DAY), 9, 1, 'approved', NULL, 1, NOW(), 1),

(NULL, 'NVIDIA AI Systems & Deep Learning Intern', 'NVIDIA', '/static/images/companies/nvidia.svg', '/static/images/companies/campus-3.jpg',
 'AI & ML', 'Pune', 'On-site', '6 Months', 55000, 75000, '₹55,000 - ₹75,000 / mo',
 'Optimize deep learning training pipelines and build interactive GPU AI demo apps.',
 'Benchmark TensorFlow models in Python\nProfile Linux workloads',
 'High-performing CS / AI students with Python, C++, ML.', 8.20, DATE_ADD(CURDATE(), INTERVAL 38 DAY), 4, 1, 'approved', NULL, 1, NOW(), 1),

-- Pending approval post by Google recruiter
(1, 'Google Cloud DevOps Intern (2027 Batch)', 'Google', '/static/images/companies/google.svg', '/static/images/companies/campus-3.jpg',
 'Cloud Computing', 'Bengaluru', 'Hybrid', '4 Months', 42000, 55000, '₹42,000 - ₹55,000 / mo',
 'Work with Site Reliability Engineers on CI/CD pipelines, Kubernetes clusters, and cloud observability.',
 'Automate deployments with Docker & Kubernetes\nMonitor service SLOs',
 'Pre-final year CS/IT students graduating in 2027.', 7.50, DATE_ADD(CURDATE(), INTERVAL 60 DAY), 6, 1, 'pending', NULL, NULL, NULL, NULL),

-- Correction requested post by Zoho recruiter
(3, 'Zoho Frontend Design Intern', 'Zoho', '/static/images/companies/zoho.svg', '/static/images/companies/campus-1.jpg',
 'UI/UX Design', 'Chennai', 'On-site', '3 Months', 15000, 22000, '₹15,000 - ₹22,000 / mo',
 'Assist in designing responsive UI screens for Zoho Workplace tools.',
 'Create Figma mockups\nBuild reusable CSS components',
 'Students pursuing CS, IT, or Design degrees.', 6.50, DATE_ADD(CURDATE(), INTERVAL 40 DAY), 4, 1, 'correction_requested',
 'Please specify exact weekly hours and include portfolio submission instructions in Eligibility Criteria.', 1, DATE_SUB(NOW(), INTERVAL 1 DAY), NULL);

-- Required Skills
INSERT INTO internship_skills (internship_id, skill_id) SELECT 1, id FROM skills WHERE name IN ('Python','HTML','CSS','JavaScript','Git');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 2, id FROM skills WHERE name IN ('React','JavaScript','HTML','CSS','MySQL','TypeScript');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 3, id FROM skills WHERE name IN ('Python','AWS','Docker','Kubernetes','Linux');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 4, id FROM skills WHERE name IN ('HTML','CSS','JavaScript','React','TypeScript');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 5, id FROM skills WHERE name IN ('Python','Machine Learning','TensorFlow','Pandas','Flask');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 6, id FROM skills WHERE name IN ('Figma','UI/UX Design','HTML','CSS','JavaScript');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 7, id FROM skills WHERE name IN ('Python','Flask','MySQL','REST API','Django');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 8, id FROM skills WHERE name IN ('Python','SQL','Pandas','Power BI');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 9, id FROM skills WHERE name IN ('Cybersecurity','Linux','Python','SQL');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 10, id FROM skills WHERE name IN ('JavaScript','React','Bootstrap','REST API','Node.js','MongoDB');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 11, id FROM skills WHERE name IN ('Python','MySQL','SQL','Power BI');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 12, id FROM skills WHERE name IN ('Python','C++','Machine Learning','Deep Learning','TensorFlow');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 13, id FROM skills WHERE name IN ('Docker','Kubernetes','Linux','AWS','Python');
INSERT INTO internship_skills (internship_id, skill_id) SELECT 14, id FROM skills WHERE name IN ('Figma','UI/UX Design','HTML','CSS');

-- Applications
INSERT INTO applications
    (user_id, internship_id, match_percentage, cover_letter, status, admin_notes, applied_at, reviewed_at, shortlisted_at, decision_at)
VALUES
(1, 1, 100.00, 'Excited to contribute my Python, JavaScript, and full-stack web experience to Google.', 'Shortlisted', 'Strong project portfolio and 100% skill match.', DATE_SUB(NOW(), INTERVAL 10 DAY), DATE_SUB(NOW(), INTERVAL 7 DAY), DATE_SUB(NOW(), INTERVAL 3 DAY), NULL),
(1, 2, 83.33, 'Built multiple responsive React + MySQL web apps and eager to grow with Microsoft.', 'Under Review', 'Technical evaluation scheduled for next week.', DATE_SUB(NOW(), INTERVAL 6 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY), NULL, NULL),
(1, 7, 80.00, 'Passionate about Python Flask backends and normalized MySQL database design.', 'Applied', NULL, DATE_SUB(NOW(), INTERVAL 2 DAY), NULL, NULL, NULL),
(1, 3, 20.00, 'Eager to learn AWS and containerization deeply.', 'Rejected', 'Missing core AWS, Docker, and Linux requirements.', DATE_SUB(NOW(), INTERVAL 18 DAY), DATE_SUB(NOW(), INTERVAL 14 DAY), NULL, DATE_SUB(NOW(), INTERVAL 12 DAY)),
(2, 5, 100.00, 'Experienced with TensorFlow, Pandas, and Flask ML APIs.', 'Selected', 'Offer letter sent!', DATE_SUB(NOW(), INTERVAL 22 DAY), DATE_SUB(NOW(), INTERVAL 18 DAY), DATE_SUB(NOW(), INTERVAL 14 DAY), DATE_SUB(NOW(), INTERVAL 8 DAY)),
(2, 8, 100.00, 'Skilled in SQL, Pandas, and Power BI dashboards.', 'Shortlisted', 'Great analytics case study.', DATE_SUB(NOW(), INTERVAL 9 DAY), DATE_SUB(NOW(), INTERVAL 5 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY), NULL),
(3, 3, 100.00, 'Hands-on with AWS, Docker, Kubernetes, and Linux.', 'Shortlisted', 'Excellent cloud alignment.', DATE_SUB(NOW(), INTERVAL 11 DAY), DATE_SUB(NOW(), INTERVAL 8 DAY), DATE_SUB(NOW(), INTERVAL 4 DAY), NULL),
(4, 6, 100.00, 'I design accessible interfaces in Figma and implement them in HTML/CSS/JS.', 'Under Review', 'Reviewing Figma portfolio.', DATE_SUB(NOW(), INTERVAL 4 DAY), DATE_SUB(NOW(), INTERVAL 1 DAY), NULL, NULL),
(5, 7, 60.00, 'Strong backend fundamentals with Python, MySQL, and REST APIs.', 'Applied', NULL, DATE_SUB(NOW(), INTERVAL 3 DAY), NULL, NULL, NULL);

-- Notifications (Student, Admin, Company)
INSERT INTO notifications (user_id, admin_id, company_id, title, message, type, link, is_read, created_at) VALUES
(1, NULL, NULL, 'You are Shortlisted! 🎉', 'Your application for Google Summer Software Internship has been shortlisted.', 'success', '/student/applications', 0, DATE_SUB(NOW(), INTERVAL 3 DAY)),
(1, NULL, NULL, 'New 80%+ Skill Matches', 'Meta Frontend Engineering Intern and Zoho Python Backend Intern match over 80% of your skills!', 'recommendation', '/student/recommendations', 0, DATE_SUB(NOW(), INTERVAL 2 DAY)),
(NULL, 1, NULL, 'Company Verification Pending', 'NovaTech AI Labs registered and is waiting for admin verification.', 'warning', '/admin/companies', 0, DATE_SUB(NOW(), INTERVAL 2 DAY)),
(NULL, 1, NULL, 'Internship Approval Pending', 'Google submitted "Google Cloud DevOps Intern (2027 Batch)" for review.', 'info', '/admin/approvals', 0, DATE_SUB(NOW(), INTERVAL 1 DAY)),
(NULL, NULL, 1, 'Internship Pending Approval', 'Your post "Google Cloud DevOps Intern (2027 Batch)" is under admin review.', 'info', '/company/internships', 0, DATE_SUB(NOW(), INTERVAL 1 DAY)),
(NULL, NULL, 3, 'Correction Requested', 'Admin requested minor edits on "Zoho Frontend Design Intern".', 'warning', '/company/internships', 0, DATE_SUB(NOW(), INTERVAL 1 DAY)),
(NULL, NULL, 3, 'New Student Application', 'Vignesh S applied to Zoho Python Backend Intern (80% match).', 'application', '/company/applications', 0, DATE_SUB(NOW(), INTERVAL 2 DAY));

-- Admin Logs
INSERT INTO admin_logs (admin_id, action, target_type, target_id, details, created_at) VALUES
(1, 'Approved Company', 'company', 1, 'Verified and approved Google recruiter account.', DATE_SUB(NOW(), INTERVAL 60 DAY)),
(1, 'Approved Company', 'company', 2, 'Verified and approved Microsoft recruiter account.', DATE_SUB(NOW(), INTERVAL 55 DAY)),
(1, 'Approved Internship', 'internship', 1, 'Published Google Summer Software Internship to student portal.', DATE_SUB(NOW(), INTERVAL 20 DAY)),
(1, 'Requested Correction', 'internship', 14, 'Requested weekly hours and portfolio instructions on Zoho Frontend Design Intern.', DATE_SUB(NOW(), INTERVAL 1 DAY));
