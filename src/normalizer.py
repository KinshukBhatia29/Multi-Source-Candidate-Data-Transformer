import re
from typing import Optional

COUNTRY_MAP = {
    'united states': 'US',
    'united states of america': 'US',
    'usa': 'US',
    'us': 'US',
    'united kingdom': 'GB',
    'uk': 'GB',
    'great britain': 'GB',
    'canada': 'CA',
    'ca': 'CA',
    'india': 'IN',
    'in': 'IN',
    'germany': 'DE',
    'de': 'DE',
    'france': 'FR',
    'fr': 'FR',
    'australia': 'AU',
    'au': 'AU',
    'singapore': 'SG',
    'sg': 'SG',
    'japan': 'JP',
    'jp': 'JP',
}

SKILL_MAP = {
    'javascript': 'JavaScript',
    'js': 'JavaScript',
    'typescript': 'TypeScript',
    'ts': 'TypeScript',
    'nodejs': 'Node.js',
    'node.js': 'Node.js',
    'node': 'Node.js',
    'python': 'Python',
    'python3': 'Python',
    'py': 'Python',
    'golang': 'Go',
    'go': 'Go',
    'react': 'React',
    'reactjs': 'React',
    'react.js': 'React',
    'vue': 'Vue.js',
    'vuejs': 'Vue.js',
    'angular': 'Angular',
    'kubernetes': 'Kubernetes',
    'k8s': 'Kubernetes',
    'docker': 'Docker',
    'aws': 'AWS',
    'amazon web services': 'AWS',
    'gcp': 'GCP',
    'google cloud': 'GCP',
    'azure': 'Azure',
    'postgresql': 'PostgreSQL',
    'postgres': 'PostgreSQL',
    'mongodb': 'MongoDB',
    'mongo': 'MongoDB',
    'mysql': 'MySQL',
    'redis': 'Redis',
    'graphql': 'GraphQL',
    'css': 'CSS',
    'html': 'HTML',
    'sql': 'SQL',
    'java': 'Java',
    'c++': 'C++',
    'cpp': 'C++',
    'rust': 'Rust',
}

MONTH_MAP = {
    'jan': '01', 'january': '01',
    'feb': '02', 'february': '02',
    'mar': '03', 'march': '03',
    'apr': '04', 'april': '04',
    'may': '05',
    'jun': '06', 'june': '06',
    'jul': '07', 'july': '07',
    'aug': '08', 'august': '08',
    'sep': '09', 'september': '09',
    'oct': '10', 'october': '10',
    'nov': '11', 'november': '11',
    'dec': '12', 'december': '12'
}

def normalize_phone(phone: str) -> Optional[str]:
    if not phone:
        return None
    
    # Strip spaces, dashes, parentheses
    digits = re.sub(r'[\s\-\(\)]', '', phone)
    
    if digits.startswith('+'):
        numbers_only = re.sub(r'\D', '', digits[1:])
        return f"+{numbers_only}" if numbers_only else None
    
    digits = re.sub(r'\D', '', digits)
    if not digits:
        return None
        
    if len(digits) == 10:
        return f"+1{digits}"
        
    return f"+{digits}"

def normalize_date(date_str: str) -> Optional[str]:
    if not date_str:
        return None
    
    clean_str = date_str.strip().lower()
    
    if clean_str in ['present', 'current', 'now']:
        return 'Present'
        
    # Pattern 1: YYYY-MM-DD or YYYY-MM
    iso_match = re.match(r'^(\d{4})[-\/](\d{1,2})(?:[-\/](\d{1,2}))?$', clean_str)
    if iso_match:
        year = iso_match.group(1)
        month = iso_match.group(2).zfill(2)
        return f"{year}-{month}"
        
    # Pattern 2: MM/YYYY or M/YYYY
    slash_match = re.match(r'^(\d{1,2})[-\/](\d{4})$$', clean_str)
    if slash_match:
        month = slash_match.group(1).zfill(2)
        year = slash_match.group(2)
        return f"{year}-{month}"
        
    # Pattern 3: Month Year (e.g. "June 2022")
    word_match = re.match(r'^([a-z]+)\s+(\d{4})$', clean_str)
    if word_match:
        month_word = word_match.group(1)
        year = word_match.group(2)
        month_num = MONTH_MAP.get(month_word) or MONTH_MAP.get(month_word[:3])
        if month_num:
            return f"{year}-{month_num}"
            
    # Pattern 4: Bare Year
    year_match = re.match(r'^\b(\d{4})\b$', clean_str)
    if year_match:
        return f"{year_match.group(1)}-01"
        
    return None

def normalize_country(country_str: str) -> Optional[str]:
    if not country_str:
        return None
    clean_str = country_str.strip().lower()
    return COUNTRY_MAP.get(clean_str) or country_str.upper()[:2]

def normalize_skill(skill: str) -> str:
    if not skill:
        return ''
    clean_str = skill.strip().lower()
    if clean_str in SKILL_MAP:
        return SKILL_MAP[clean_str]
        
    # Title Case
    return ' '.join(word.capitalize() for word in skill.strip().split())
