import pytest
from fastapi import status


def test_create_product(client):
    """Test product creation endpoint"""
    payload = {
        "sku": "TEST-001",
        "name": "Test Product",
        "description": "Test Description"
    }
    
    response = client.post("/api/products", json=payload)
    
    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["sku"] == "TEST-001"

def test_duplicate_sku_case_insensitive(client):
    """Test SKU uniqueness is case-insensitive"""
    
    # Create first product
    client.post("/api/products", json={"sku": "ABC123", "name": "Product 1"})
    
    # Attempt to create duplicate with different case
    response = client.post("/api/products", json={"sku": "abc123", "name": "Product 2"})
    
    assert response.status_code == status.HTTP_409_CONFLICT

@pytest.mark.parametrize("page,per_page,expected_count", [
    (1, 10, 10),
    (2, 10, 10),
    (3, 10, 5),  # Last page with 5 items
])
def test_pagination(client, page, per_page, expected_count):
    """Test pagination with different page sizes"""
    
    # Create 25 test products
    for i in range(25):
        client.post("/api/products", json={"sku": f"SKU-{i}", "name": f"Product {i}"})
    
    response = client.get(f"/api/products?page={page}&per_page={per_page}")
    
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == expected_count
    assert data["total"] == 25


def test_filtering_and_status(client):
    """Filter products by SKU, name, and active flag."""
    client.post("/api/products", json={"sku": "AAA-1", "name": "Widget A"})
    client.post("/api/products", json={"sku": "BBB-2", "name": "Widget B", "active": False})

    sku_response = client.get("/api/products?sku=AAA")
    assert sku_response.status_code == 200
    assert sku_response.json()["total"] == 1

    inactive = client.get("/api/products?active=false")
    assert inactive.status_code == 200
    data = inactive.json()
    assert data["total"] == 1
    assert data["items"][0]["sku"] == "BBB-2"


def test_bulk_delete(client):
    """Delete all products via bulk delete endpoint."""
    for i in range(5):
        client.post("/api/products", json={"sku": f"BULK-{i}", "name": f"Bulk {i}"})

    response = client.delete("/api/products")
    assert response.status_code == status.HTTP_200_OK
    assert "Successfully deleted" in response.json()["message"]

    listing = client.get("/api/products")
    assert listing.status_code == 200
    assert listing.json()["total"] == 0
