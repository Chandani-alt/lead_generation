import pytest
from app.scrapers.contact_extractor import ContactExtractor
from app.processors.data_cleaner import DataCleaner


def test_email_extraction():
    """Test email extraction"""
    text = """
    Contact us at hello@example.com or support@example.com
    Invalid emails: test@, @example.com, noreply@example.com
    """
    
    emails = ContactExtractor.extract_emails(text, "example.com")
    
    assert "hello@example.com" in emails
    assert "support@example.com" in emails
    assert "noreply@example.com" not in emails


def test_phone_extraction():
    """Test phone number extraction"""
    text = """
    Call us at +1 (415) 555-1234 or +44 20 1234 5678
    Invalid: 123456, 111111111
    """
    
    phones = ContactExtractor.extract_phones(text, "US")
    
    assert len(phones) >= 1
    assert any("+1" in p for p in phones)


def test_company_name_cleaning():
    """Test company name normalization"""
    test_cases = [
        ("Test Company | LinkedIn", "Test Company"),
        ("  ACME Corp  ", "Acme Corp"),
        ("Startup Inc (YC S21)", "Startup Inc"),
    ]
    
    for input_name, expected in test_cases:
        result = DataCleaner.clean_company_name(input_name)
        assert result == expected


def test_website_cleaning():
    """Test website URL normalization"""
    test_cases = [
        ("www.example.com", "https://example.com"),
        ("https://WWW.EXAMPLE.COM/", "https://example.com"),
        ("http://example.com/contact/", "https://example.com/contact"),
    ]
    
    for input_url, expected in test_cases:
        result = DataCleaner.clean_website(input_url)
        assert result == expected


def test_location_parsing():
    """Test location parsing"""
    test_cases = [
        ("San Francisco, CA", {"city": "San Francisco", "country": "CA"}),
        ("United States", {"city": None, "country": "United States"}),
    ]
    
    for input_loc, expected in test_cases:
        result = DataCleaner.clean_location(input_loc)
        assert result == expected

