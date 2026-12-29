from pydantic import BaseModel, EmailStr, Field


class CustomerCreate(BaseModel):
    customer_id: str
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    phone: str = Field(min_length=10, max_length=15)
    address: str | None = None
    password: str = Field(min_length=8, max_length=128)

class CustomerLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

class CustomerAddressUpdate(BaseModel):
    address: str = Field(min_length=10, max_length=500)


class CustomerProfileUpdate(BaseModel):

    full_name: str = Field(
        min_length=2,
        max_length=100
    )

    phone: str = Field(
        min_length=10,
        max_length=15,
        pattern=r"^\+?[0-9]{10,14}$"
    )

    address: str = Field(
        min_length=10,
        max_length=500
    )