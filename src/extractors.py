import os
import csv
import json
import re
from typing import List
from .models import RawCandidate, RawExperience, RawEducation, RawLocation, RawLinks

# Regular expressions for text scanning
EMAIL_REGEX = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
PHONE_REGEX = r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
LINKEDIN_URL_REGEX = r'(?:https?://)?(?:www\.)?linkedin\.com/in/[a-zA-Z0-9_-]+'
GITHUB_URL_REGEX = r'(?:https?://)?(?:www\.)?github\.com/[a-zA-Z0-9_-]+'

def extract_from_csv(file_path: str) -> List[RawCandidate]:
    candidates = []
    with open(file_path, mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            raw_exp = []
            current_company = row.get('Current Company', '').strip()
            title = row.get('Title', '').strip()
            
            if current_company or title:
                raw_exp.append(RawExperience(
                    company=current_company or 'Unknown Company',
                    title=title or 'Software Engineer',
                    start=None,
                    end='Present',
                    summary=None
                ))

            candidate = RawCandidate(
                sourceName=os.path.basename(file_path),
                sourceType='csv',
                confidence=0.80,
                full_name=row.get('Name', '').strip() or None,
                emails=[row['Email'].strip()] if row.get('Email') else [],
                phones=[row['Phone'].strip()] if row.get('Phone') else [],
                location=None,
                links=RawLinks(),
                headline=f"{title} at {current_company}" if title and current_company else (title or None),
                years_experience=None,
                skills=[],
                experience=raw_exp,
                education=[]
            )
            candidates.append(candidate)
    return candidates

def extract_from_ats_json(file_path: str) -> List[RawCandidate]:
    candidates = []
    with open(file_path, mode='r', encoding='utf-8') as f:
        data = json.load(f)
    
    items = data if isinstance(data, list) else [data]
    for item in items:
        raw_exp = []
        prev_employer = item.get('prev_employer', '').strip()
        current_role = item.get('current_role', '').strip()
        
        if prev_employer or current_role:
            raw_exp.append(RawExperience(
                company=prev_employer or 'Unknown Company',
                title=current_role or 'Software Engineer',
                start=None,
                end='Present',
                summary=None
            ))

        candidate = RawCandidate(
            sourceName=os.path.basename(file_path),
            sourceType='ats_json',
            confidence=0.95,
            full_name=item.get('candidate_full_name', '').strip() or None,
            emails=[item['contact_email'].strip()] if item.get('contact_email') else [],
            phones=[item['contact_number'].strip()] if item.get('contact_number') else [],
            location=None,
            links=RawLinks(),
            headline=f"{current_role} at {prev_employer}" if current_role and prev_employer else (current_role or None),
            years_experience=float(item['years_exp']) if item.get('years_exp') is not None else None,
            skills=item.get('skills_list', []),
            experience=raw_exp,
            education=[]
        )
        candidates.append(candidate)
    return candidates

def extract_from_github_json(file_path: str) -> RawCandidate:
    with open(file_path, mode='r', encoding='utf-8') as f:
        item = json.load(f)
        
    location = None
    if item.get('location'):
        location = RawLocation(city=item['location'].strip())

    links = RawLinks(
        github=item.get('html_url'),
        portfolio=item.get('blog')
    )

    return RawCandidate(
        sourceName=os.path.basename(file_path),
        sourceType='github_json',
        confidence=0.85,
        full_name=item.get('name', '').strip() or None,
        emails=[item['email'].strip()] if item.get('email') else [],
        phones=[],
        location=location,
        links=links,
        headline=item.get('bio', '').strip() or None,
        years_experience=None,
        skills=item.get('languages', []),
        experience=[],
        education=[]
    )

def extract_from_linkedin_txt(file_path: str) -> RawCandidate:
    with open(file_path, mode='r', encoding='utf-8') as f:
        content = f.read()
        
    lines = [line.strip() for line in content.split('\n') if line.strip()]
    if not lines:
        raise ValueError("Empty file content")

    full_name = lines[0]
    headline = lines[1] if len(lines) > 1 and 'contact' not in lines[1].lower() else None

    # Scan for contacts
    emails = re.findall(EMAIL_REGEX, content)
    phones = re.findall(PHONE_REGEX, content)
    linkedin_urls = re.findall(LINKEDIN_URL_REGEX, content)

    # Parse location
    location = None
    loc_line = next((l for l in lines if any(k in l for k in ['United States', 'US', 'India', 'San Francisco'])), None)
    if loc_line:
        parts = loc_line.split(',')
        location = RawLocation(
            city=parts[0].strip() if len(parts) > 0 else None,
            region=parts[1].strip() if len(parts) > 1 else None,
            country=parts[-1].strip() if len(parts) > 0 else None
        )

    # Experience, Skills, Education parsing state machine
    experience = []
    skills = []
    education = []
    
    mode = 'none'
    temp_exp = {}
    temp_edu = {}

    for i in range(2, len(lines)):
        line = lines[i]
        
        if line.lower() == 'experience:':
            mode = 'experience'
            continue
        elif line.lower() == 'skills:':
            mode = 'skills'
            continue
        elif line.lower() == 'education:':
            mode = 'education'
            continue

        if mode == 'experience':
            # Look for date range lines
            # e.g., "June 2022 to Present (San Francisco, CA)"
            date_match = re.search(r'(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{4}\s+to\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?\s+\d{4}|Present)', line, re.I)
            
            if date_match:
                if temp_exp.get('company') and temp_exp.get('title'):
                    parts = line.split(' to ')
                    temp_exp['start'] = parts[0].strip().split(' ')[-2] + ' ' + parts[0].strip().split(' ')[-1] if len(parts[0].strip().split(' ')) >= 2 else parts[0].strip()
                    temp_exp['end'] = parts[1].split('(')[0].strip() if len(parts) > 1 else 'Present'
                    experience.append(RawExperience(**temp_exp))
                    temp_exp = {}
            elif line.startswith('-'):
                if experience:
                    last = experience[-1]
                    summary_text = line[1:].strip()
                    last.summary = f"{last.summary} {summary_text}" if last.summary else summary_text
            else:
                if not temp_exp.get('company'):
                    temp_exp['company'] = line
                elif not temp_exp.get('title'):
                    temp_exp['title'] = line
                else:
                    temp_exp = {'company': line}

        elif mode == 'skills':
            parts = [s.strip() for s in line.split(',') if s.strip()]
            skills.extend(parts)

        elif mode == 'education':
            if 'graduated:' in line.lower() or 'completed:' in line.lower():
                year_match = re.search(r'\b\d{4}\b', line)
                if temp_edu.get('institution') and year_match:
                    temp_edu['end_year'] = int(year_match.group(0))
                    education.append(RawEducation(**temp_edu))
                    temp_edu = {}
            else:
                if not temp_edu.get('institution'):
                    temp_edu['institution'] = line
                elif not temp_edu.get('degree'):
                    temp_edu['degree'] = line

    return RawCandidate(
        sourceName=os.path.basename(file_path),
        sourceType='linkedin_txt',
        confidence=0.90,
        full_name=full_name,
        emails=emails,
        phones=phones,
        location=location,
        links=RawLinks(linkedin=linkedin_urls[0] if linkedin_urls else None),
        headline=headline,
        years_experience=None,
        skills=skills,
        experience=experience,
        education=education
    )

def extract_from_recruiter_notes_txt(file_path: str) -> RawCandidate:
    with open(file_path, mode='r', encoding='utf-8') as f:
        content = f.read()
        
    lines = [line.strip() for line in content.split('\n') if line.strip()]
    
    full_name = None
    emails = re.findall(EMAIL_REGEX, content)
    phones = re.findall(PHONE_REGEX, content)
    skills = []
    experience = []
    education = []
    
    for line in lines:
        if line.lower().startswith('name:'):
            full_name = line.split(':', 1)[1].strip() or None
            
        if 'skills' in line.lower() and ':' in line:
            parts = line.split(':', 1)[1].split(',')
            skills.extend([s.strip() for s in parts if s.strip()])
            
        # Experience regex matches: "He has been at Meta since 2021-03 working as a Tech Lead"
        current_match = re.search(r'at\s+([a-zA-Z0-9]+)\s+since\s+(\d{4}-\d{2})\s+working\s+as\s+(?:a\s+)?([a-zA-Z0-9\s]+?)(?:\.|$|\()', line, re.I)
        if current_match:
            experience.append(RawExperience(
                company=current_match.group(1),
                title=current_match.group(3).strip(),
                start=current_match.group(2),
                end='Present',
                summary=None
            ))
            
        # Past experience matches: "worked at Yahoo as a Software Developer from 2019-01 to 2021-02"
        past_match = re.search(r'worked\s+at\s+([a-zA-Z0-9]+)\s+as\s+(?:a\s+)?([a-zA-Z0-9\s]+?)\s+from\s+(\d{4}-\d{2})\s+to\s+(\d{4}-\d{2})', line, re.I)
        if past_match:
            experience.append(RawExperience(
                company=past_match.group(1),
                title=past_match.group(2).strip(),
                start=past_match.group(3),
                end=past_match.group(4),
                summary=None
            ))

        # Education matches: "Completed his BS in CS from UC Berkeley in 2018."
        edu_match = re.search(r'(?:BS|MS|PhD|Bachelor|Master|Degree)\s+in\s+([a-zA-Z0-9\s]+)\s+from\s+([a-zA-Z0-9\s]+)\s+in\s+(\d{4})', line, re.I)
        if edu_match:
            degree_match = re.search(r'(BS|MS|PhD|Bachelor|Master)', line, re.I)
            education.append(RawEducation(
                institution=edu_match.group(2).strip(),
                degree=degree_match.group(0) if degree_match else 'Degree',
                field=edu_match.group(1).strip(),
                end_year=int(edu_match.group(3))
            ))

    if not full_name and len(lines) > 1 and lines[1].lower().startswith('name:'):
        full_name = lines[1].split(':', 1)[1].strip() or None

    location = None
    loc_line = next((l for l in lines if l.lower().startswith('location:')), None)
    if loc_line:
        parts = loc_line.split(':', 1)[1].split(',')
        location = RawLocation(
            city=parts[0].strip() if len(parts) > 0 else None,
            region=parts[1].strip() if len(parts) > 1 else None,
            country=parts[-1].strip() if len(parts) > 0 else None
        )

    return RawCandidate(
        sourceName=os.path.basename(file_path),
        sourceType='recruiter_notes_txt',
        confidence=0.60,
        full_name=full_name,
        emails=emails,
        phones=phones,
        location=location,
        links=RawLinks(),
        headline=None,
        years_experience=None,
        skills=skills,
        experience=experience,
        education=education
    )

def extract_directory(dir_path: str) -> List[RawCandidate]:
    candidates = []
    for file in os.listdir(dir_path):
        full_path = os.path.join(dir_path, file)
        if os.path.isdir(full_path):
            continue
            
        ext = os.path.splitext(file)[1].lower()
        name = file.lower()
        
        try:
            if ext == '.csv':
                candidates.extend(extract_from_csv(full_path))
            elif ext == '.json' and 'ats' in name:
                candidates.extend(extract_from_ats_json(full_path))
            elif ext == '.json' and 'github' in name:
                candidates.append(extract_from_github_json(full_path))
            elif ext == '.txt' and 'linkedin' in name:
                candidates.append(extract_from_linkedin_txt(full_path))
            elif ext == '.txt' and ('notes' in name or 'recruiter' in name):
                candidates.append(extract_from_recruiter_notes_txt(full_path))
        except Exception as e:
            print(f"[Ingestion Warning] Error reading file {file}: {e}")
            
    return candidates
