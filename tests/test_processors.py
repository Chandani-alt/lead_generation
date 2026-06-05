import pytest
from app.processors.enrichment import DataEnricher


def test_confidence_calculation(sample_lead_data):
    """Test confidence score calculation"""
    
    # Full data
    score = DataEnricher.calculate_confidence(sample_lead_data)
    assert score == 1.0
    
    # Missing email
    data = sample_lead_data.copy()
    data["email"] = None
    score = DataEnricher.calculate_confidence(data)
    assert score == 0.6
    
    # Only company name
    minimal_data = {"company_name": "Test"}
    score = DataEnricher.calculate_confidence(minimal_data)
    assert score == 0.0
