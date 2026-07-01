import pytest
from src.normalizer import normalize_phone, normalize_date, normalize_country, normalize_skill
from src.merger import cluster_candidates, merge_candidates, merge_cluster
from src.projector import get_value_at_path, project_profile
from src.models import RawCandidate, CanonicalProfile, RawExperience, RawLinks, ProjectorConfig

def test_normalizer_phone():
    assert normalize_phone('+1 (555) 019-2834') == '+15550192834'
    assert normalize_phone('555-019-2834') == '+15550192834'
    assert normalize_phone('+44 1234 567890') == '+441234567890'
    assert normalize_phone('') is None

def test_normalizer_date():
    assert normalize_date('June 2022') == '2022-06'
    assert normalize_date('Jun 2022') == '2022-06'
    assert normalize_date('06/2022') == '2022-06'
    assert normalize_date('2022-06-15') == '2022-06'
    assert normalize_date('2022') == '2022-01'
    assert normalize_date('Present') == 'Present'
    assert normalize_date('invalid') is None

def test_normalizer_country():
    assert normalize_country('United States') == 'US'
    assert normalize_country('USA') == 'US'
    assert normalize_country('US') == 'US'
    assert normalize_country('Germany') == 'DE'
    assert normalize_country('unknown') == 'UN'

def test_normalizer_skill():
    assert normalize_skill('javascript') == 'JavaScript'
    assert normalize_skill('js') == 'JavaScript'
    assert normalize_skill('golang') == 'Go'
    assert normalize_skill('k8s') == 'Kubernetes'
    assert normalize_skill('custom_skill') == 'Custom_skill'

def test_clustering_and_merger():
    c1 = RawCandidate(
        sourceName='file1.csv',
        sourceType='csv',
        confidence=0.8,
        full_name='Alice Smith',
        emails=['alice@example.com'],
        phones=['+15551112222'],
        location=None,
        links=RawLinks(),
        headline='Senior Software Engineer',
        years_experience=None,
        skills=[],
        experience=[RawExperience(company='Google', title='Senior Software Engineer', start='2020-01', end='Present', summary=None)],
        education=[]
    )

    c2 = RawCandidate(
        sourceName='file2.json',
        sourceType='ats_json',
        confidence=0.95,
        full_name='Alice M. Smith',
        emails=['alice@example.com'],
        phones=['+15551112222'],
        location=None,
        links=RawLinks(),
        headline='Staff Software Engineer',
        years_experience=5,
        skills=['typescript', 'aws'],
        experience=[RawExperience(company='Google LLC', title='Staff Software Engineer', start='2020-01', end='Present', summary='Lead team')],
        education=[]
    )

    # Cluster test
    clusters = cluster_candidates([c1, c2])
    assert len(clusters) == 1
    assert len(clusters[0]) == 2

    # Merge test
    canonical = merge_candidates([c1, c2])[0]
    assert canonical.full_name == 'Alice M. Smith'  # ATS JSON name beats CSV
    assert canonical.headline == 'Staff Software Engineer'  # ATS JSON headline beats CSV
    assert canonical.years_experience == 5
    assert canonical.emails == ['alice@example.com']
    assert canonical.phones == ['+15551112222']

    skill_names = [s.name for s in canonical.skills]
    assert 'TypeScript' in skill_names
    assert 'AWS' in skill_names

    name_prov = next((p for p in canonical.provenance if p.field == 'full_name'), None)
    assert name_prov is not None
    assert name_prov.source == 'file2.json'
    assert name_prov.confidence == 0.95

def test_cyclic_dates_fix():
    cyclic_candidate = RawCandidate(
        sourceName='cyclic.txt',
        sourceType='recruiter_notes_txt',
        confidence=0.6,
        full_name='Cyclic Tester',
        emails=['cyclic@example.com'],
        phones=[],
        location=None,
        links=RawLinks(),
        headline=None,
        years_experience=None,
        skills=[],
        experience=[RawExperience(company='A Company', title='Dev', start='2023-05', end='2022-01', summary=None)],
        education=[]
    )

    canonical = merge_candidates([cyclic_candidate])[0]
    assert canonical.experience[0].start == '2023-05'
    assert canonical.experience[0].end is None  # End date before start date -> corrected to None

    end_prov = next((p for p in canonical.provenance if p.field == 'experience[A Company].end'), None)
    assert end_prov is not None
    assert end_prov.confidence == 0.10

def test_projector():
    profile = CanonicalProfile(
        candidate_id='12345',
        full_name='Charlie Brown',
        emails=['charlie@example.com', 'charlie.work@example.com'],
        phones=['+15559998888'],
        location={'city': 'San Francisco', 'region': 'CA', 'country': 'US'},
        links=RawLinks(linkedin='https://linkedin.com/in/charlie'),
        headline='Senior Backend Engineer',
        years_experience=8,
        skills=[
            {'name': 'Go', 'confidence': 0.95, 'sources': ['linkedin.txt']},
            {'name': 'Java', 'confidence': 0.9, 'sources': ['linkedin.txt']}
        ],
        experience=[],
        education=[],
        provenance=[],
        overall_confidence=0.92
    )

    # Path resolution test
    assert get_value_at_path(profile, 'full_name') == 'Charlie Brown'
    assert get_value_at_path(profile, 'location.city') == 'San Francisco'
    assert get_value_at_path(profile, 'emails[0]') == 'charlie@example.com'
    assert get_value_at_path(profile, 'emails[1]') == 'charlie.work@example.com'
    assert get_value_at_path(profile, 'skills[].name') == ['Go', 'Java']

    # Project profile test
    config = ProjectorConfig(
        fields=[
            {'path': 'name', 'from': 'full_name', 'type': 'string', 'required': True},
            {'path': 'primary_email', 'from': 'emails[0]', 'type': 'string', 'required': True},
            {'path': 'work_phone', 'from': 'phones[0]', 'type': 'string'},
            {'path': 'skill_names', 'from': 'skills[].name', 'type': 'string[]'},
            {'path': 'location_info', 'from': 'location', 'type': 'object'}
        ],
        include_confidence=True,
        on_missing='null'
    )

    projected = project_profile(profile, config)
    assert projected['name'] == 'Charlie Brown'
    assert projected['primary_email'] == 'charlie@example.com'
    assert projected['work_phone'] == '+15559998888'
    assert projected['skill_names'] == ['Go', 'Java']
    assert projected['location_info'] == {'city': 'San Francisco', 'region': 'CA', 'country': 'US'}
    assert projected['overall_confidence'] == 0.92
