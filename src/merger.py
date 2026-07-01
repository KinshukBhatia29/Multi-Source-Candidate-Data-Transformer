import uuid
import math
import re
from typing import List, Dict, Set
from .models import RawCandidate, CanonicalProfile, RawExperience, RawEducation, CanonicalSkill, ProvenanceEntry, RawLocation, RawLinks
from .normalizer import normalize_phone, normalize_date, normalize_country, normalize_skill

SOURCE_RELIABILITY: Dict[str, float] = {
    'ats_json': 0.95,
    'linkedin_txt': 0.90,
    'github_json': 0.85,
    'csv': 0.80,
    'recruiter_notes_txt': 0.60,
}

UUID_NAMESPACE = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8')

class UnionFind:
    def __init__(self, size: int):
        self.parent = list(range(size))

    def find(self, i: int) -> int:
        if self.parent[i] == i:
            return i
        self.parent[i] = self.find(self.parent[i])  # path compression
        return self.parent[i]

    def union(self, i: int, j: int):
        root_i = self.find(i)
        root_j = self.find(j)
        if root_i != root_j:
            self.parent[root_i] = root_j

def normalize_raw_candidate(raw: RawCandidate) -> RawCandidate:
    # Normalize email strings
    emails = [e.strip().lower() for e in raw.emails if e.strip()]
    
    # Normalize phones
    phones = [p for p in (normalize_phone(phone) for phone in raw.phones) if p]

    # Normalize location
    location = None
    if raw.location:
        location = RawLocation(
            city=raw.location.city.strip() if raw.location.city else None,
            region=raw.location.region.strip() if raw.location.region else None,
            country=normalize_country(raw.location.country) if raw.location.country else None
        )

    # Normalize links
    links = RawLinks(
        linkedin=raw.links.linkedin.strip() if raw.links.linkedin else None,
        github=raw.links.github.strip() if raw.links.github else None,
        portfolio=raw.links.portfolio.strip() if raw.links.portfolio else None,
        other=[l.strip() for l in raw.links.other if l.strip()]
    )

    # Normalize skills
    skills = [s for s in (normalize_skill(skill) for skill in raw.skills) if s]

    # Normalize experience
    experience = [
        RawExperience(
            company=exp.company.strip(),
            title=exp.title.strip(),
            start=normalize_date(exp.start) if exp.start else None,
            end=normalize_date(exp.end) if exp.end else None,
            summary=exp.summary.strip() if exp.summary else None
        )
        for exp in raw.experience
    ]

    # Normalize education
    education = [
        RawEducation(
            institution=edu.institution.strip(),
            degree=edu.degree.strip() if edu.degree else None,
            field=edu.field.strip() if edu.field else None,
            end_year=edu.end_year
        )
        for edu in raw.education
    ]

    return RawCandidate(
        sourceName=raw.sourceName,
        sourceType=raw.sourceType,
        confidence=raw.confidence,
        full_name=raw.full_name.strip() if raw.full_name else None,
        emails=emails,
        phones=phones,
        location=location,
        links=links,
        headline=raw.headline.strip() if raw.headline else None,
        years_experience=raw.years_experience,
        skills=skills,
        experience=experience,
        education=education
    )

def cluster_candidates(raw_candidates: List[RawCandidate]) -> List[List[RawCandidate]]:
    normalized = [normalize_raw_candidate(c) for c in raw_candidates]
    n = len(normalized)
    uf = UnionFind(n)

    for i in range(n):
        for j in range(i + 1, n):
            c1 = normalized[i]
            c2 = normalized[j]
            match = False

            # 1. Match by emails
            common_emails = set(c1.emails) & set(c2.emails)
            if common_emails:
                match = True

            # 2. Match by phones
            if not match:
                common_phones = set(c1.phones) & set(c2.phones)
                if common_phones:
                    match = True

            # 3. Match by LinkedIn URLs
            if not match and c1.links.linkedin and c2.links.linkedin:
                if c1.links.linkedin.lower() == c2.links.linkedin.lower():
                    match = True

            # 4. Match by GitHub URLs
            if not match and c1.links.github and c2.links.github:
                if c1.links.github.lower() == c2.links.github.lower():
                    match = True

            # 5. Match by exact Name as fallback
            if not match and c1.full_name and c2.full_name:
                name1 = re.sub(r'[^a-z]', '', c1.full_name.lower())
                name2 = re.sub(r'[^a-z]', '', c2.full_name.lower())
                if name1 == name2:
                    c1_has_contact = bool(c1.emails or c1.phones)
                    c2_has_contact = bool(c2.emails or c2.phones)
                    if not c1_has_contact or not c2_has_contact:
                        match = True

            if match:
                uf.union(i, j)

    # Group by parent root
    clusters_map: Dict[int, List[RawCandidate]] = {}
    for i in range(n):
        root = uf.find(i)
        if root not in clusters_map:
            clusters_map[root] = []
        clusters_map[root].append(normalized[i])

    return list(clusters_map.values())

def merge_cluster(cluster: List[RawCandidate]) -> CanonicalProfile:
    # Sort candidates by source reliability descending, then completeness
    def get_sort_score(c: RawCandidate):
        score = SOURCE_RELIABILITY[c.sourceType]
        filled = 0
        if c.full_name: filled += 1
        if c.emails: filled += 1
        if c.phones: filled += 1
        if c.location: filled += 1
        if c.headline: filled += 1
        if c.experience: filled += 1
        if c.education: filled += 1
        if c.skills: filled += 1
        return score + (filled / 100.0)

    sorted_cluster = sorted(cluster, key=get_sort_score, reverse=True)
    primary = sorted_cluster[0]

    # Deterministic candidate UUID
    emails = []
    for c in cluster:
        for email in c.emails:
            if email not in emails:
                emails.append(email)
                
    primary_email = emails[0] if emails else (primary.full_name or 'unknown-candidate')
    candidate_id = str(uuid.uuid5(UUID_NAMESPACE, primary_email))

    phones = []
    for c in cluster:
        for phone in c.phones:
            if phone not in phones:
                phones.append(phone)

    # Merge links
    linkedin = next((c.links.linkedin for c in cluster if c.links.linkedin), None)
    github = next((c.links.github for c in cluster if c.links.github), None)
    portfolio = next((c.links.portfolio for c in cluster if c.links.portfolio), None)
    
    other_links = []
    for c in cluster:
        for link in c.links.other:
            if link not in other_links and link not in [linkedin, github, portfolio]:
                other_links.append(link)

    provenance: List[ProvenanceEntry] = []
    def add_provenance(field: str, source: str, source_type: str):
        provenance.append(ProvenanceEntry(
            field=field,
            source=source,
            method='regex_extraction' if source_type in ['linkedin_txt', 'recruiter_notes_txt'] else 'direct_mapping',
            confidence=SOURCE_RELIABILITY[source_type]
        ))

    # Resolve single fields
    name_candidate = next((c for c in sorted_cluster if c.full_name), None)
    full_name = name_candidate.full_name if name_candidate else None
    if name_candidate:
        add_provenance('full_name', name_candidate.sourceName, name_candidate.sourceType)

    headline_candidate = next((c for c in sorted_cluster if c.headline), None)
    headline = headline_candidate.headline if headline_candidate else None
    if headline_candidate:
        add_provenance('headline', headline_candidate.sourceName, headline_candidate.sourceType)

    location_candidate = next((c for c in sorted_cluster if c.location and (c.location.city or c.location.country)), None)
    location = location_candidate.location if location_candidate else None
    if location_candidate:
        add_provenance('location', location_candidate.sourceName, location_candidate.sourceType)

    exp_candidate = next((c for c in sorted_cluster if c.years_experience is not None), None)
    years_experience = exp_candidate.years_experience if exp_candidate else None
    if exp_candidate:
        add_provenance('years_experience', exp_candidate.sourceName, exp_candidate.sourceType)

    # Provenance for lists
    for c in cluster:
        if c.emails:
            add_provenance('emails', c.sourceName, c.sourceType)
        if c.phones:
            add_provenance('phones', c.sourceName, c.sourceType)

    # Merge Skills
    skills_map: Dict[str, Dict[str, any]] = {}
    for c in cluster:
        for s in c.skills:
            if s not in skills_map:
                skills_map[s] = {'sources': set(), 'confidences': []}
            skills_map[s]['sources'].add(c.sourceName)
            skills_map[s]['confidences'].append(SOURCE_RELIABILITY[c.sourceType])

    skills: List[CanonicalSkill] = []
    for name, data in skills_map.items():
        # Probabilistic OR
        prob_or = 1.0 - math.prod(1.0 - conf for conf in data['confidences'])
        confidence = round(min(0.99, prob_or), 3)
        skills.append(CanonicalSkill(
            name=name,
            confidence=confidence,
            sources=list(data['sources'])
        ))

    # Merge Experience (deduplicate jobs at the same company)
    experience: List[RawExperience] = []
    for c in cluster:
        for job in c.experience:
            clean_comp = re.sub(r'[^a-z0-9]', '', job.company.lower())
            existing = next((j for j in experience if re.sub(r'[^a-z0-9]', '', j.company.lower()) == clean_comp), None)
            
            if existing:
                current_conf = SOURCE_RELIABILITY[c.sourceType]
                if current_conf > SOURCE_RELIABILITY[primary.sourceType]:
                    if job.title: existing.title = job.title
                    if job.start: existing.start = job.start
                    if job.end: existing.end = job.end
                    if job.summary: existing.summary = job.summary
                else:
                    if not existing.start and job.start: existing.start = job.start
                    if not existing.end and job.end: existing.end = job.end
                    if not existing.summary and job.summary: existing.summary = job.summary
            else:
                experience.append(RawExperience(**job.model_dump()))

    # Chronology validation (invalid cyclic date ranges)
    for job in experience:
        if job.start and job.end and job.end != 'Present':
            try:
                # Basic string chronological check
                if job.start > job.end:
                    job.end = None
                    provenance.append(ProvenanceEntry(
                        field=f"experience[{job.company}].end",
                        source="System Engine",
                        method="heuristic_parse",
                        confidence=0.10
                    ))
            except Exception:
                pass

    # Merge Education (deduplicate by institution)
    education: List[RawEducation] = []
    for c in cluster:
        for edu in c.education:
            clean_inst = re.sub(r'[^a-z0-9]', '', edu.institution.lower())
            existing = next((e for e in education if re.sub(r'[^a-z0-9]', '', e.institution.lower()) == clean_inst), None)
            
            if existing:
                if not existing.degree and edu.degree: existing.degree = edu.degree
                if not existing.field and edu.field: existing.field = edu.field
                if not existing.end_year and edu.end_year: existing.end_year = edu.end_year
            else:
                education.append(RawEducation(**edu.model_dump()))

    # Calculate Overall Confidence
    fields_populated = 0
    total_fields = 7
    if full_name: fields_populated += 1
    if emails: fields_populated += 1
    if phones: fields_populated += 1
    if location and (location.city or location.country): fields_populated += 1
    if experience: fields_populated += 1
    if education: fields_populated += 1
    if skills: fields_populated += 1

    completeness = fields_populated / total_fields
    max_reliability = max(SOURCE_RELIABILITY[c.sourceType] for c in cluster)
    overall_confidence = round(0.7 * max_reliability + 0.3 * completeness, 3)

    return CanonicalProfile(
        candidate_id=candidate_id,
        full_name=full_name,
        emails=emails,
        phones=phones,
        location=location,
        links=RawLinks(linkedin=linkedin, github=github, portfolio=portfolio, other=other_links),
        headline=headline,
        years_experience=years_experience,
        skills=skills,
        experience=experience,
        education=education,
        provenance=provenance,
        overall_confidence=overall_confidence
    )

def merge_candidates(raw_candidates: List[RawCandidate]) -> List[CanonicalProfile]:
    clusters = cluster_candidates(raw_candidates)
    return [merge_cluster(cluster) for cluster in clusters]
