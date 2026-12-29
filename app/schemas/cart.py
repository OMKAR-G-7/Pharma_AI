from pydantic import BaseModel, Field


class CartCreate(BaseModel):
    cart_name: str = "My Cart"


class CartItemAdd(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0)