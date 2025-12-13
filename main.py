from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime

app = FastAPI(title="Distribuidora Norte de Abarrotes - API REST", version="1.0")

# ===== Seguridad básica (API Key) =====
API_KEY = "PIA-UVm-2025"

def check_key(x_api_key: Optional[str]):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="API Key inválida o faltante")

# ===== Modelos =====
class Categoria(BaseModel):
    id: int
    nombre: str

class Producto(BaseModel):
    id: int
    idCategoria: int
    nombre: str
    marca: str
    presentacion: str
    precio: float
    existencias: int

class AddCarritoIn(BaseModel):
    idCliente: int
    idProducto: int
    cantidad: int = Field(gt=0)

class UpdateCarritoIn(BaseModel):
    cantidad: int = Field(gt=0)

class CarritoItem(BaseModel):
    idItem: int
    idProducto: int
    nombre: str
    precio: float
    cantidad: int
    subtotal: float

class Carrito(BaseModel):
    idCarrito: int
    idCliente: int
    items: List[CarritoItem]
    total: float

class ConfirmarPedidoIn(BaseModel):
    idCarrito: int
    direccionEntrega: str
    notas: Optional[str] = ""

class Pedido(BaseModel):
    idPedido: int
    idCarrito: int
    fecha: str
    total: float
    estatus: str

# ===== Datos simulados (mock) =====
categorias = [
    {"id": 1, "nombre": "Lácteos"},
    {"id": 2, "nombre": "Limpieza"},
    {"id": 3, "nombre": "Bebidas"},
]

productos = [
    {"id": 10, "idCategoria": 1, "nombre": "Leche 1L", "marca": "LALA", "presentacion": "Caja 1L", "precio": 26.50, "existencias": 120},
    {"id": 11, "idCategoria": 1, "nombre": "Yogurt 1L", "marca": "Alpura", "presentacion": "Botella 1L", "precio": 38.00, "existencias": 60},
    {"id": 20, "idCategoria": 2, "nombre": "Cloro 1L", "marca": "Cloralex", "presentacion": "Botella 1L", "precio": 22.00, "existencias": 90},
    {"id": 30, "idCategoria": 3, "nombre": "Refresco 2L", "marca": "Coca-Cola", "presentacion": "PET 2L", "precio": 39.00, "existencias": 75},
]

carritos: Dict[int, dict] = {}
seq_carrito = 1
seq_item = 1
seq_pedido = 1
pedidos: Dict[int, dict] = {}

# ===== Helpers =====
def find_producto(pid: int) -> dict:
    for p in productos:
        if p["id"] == pid:
            return p
    return {}

def calcular_total(items: List[dict]) -> float:
    return round(sum(i["subtotal"] for i in items), 2)

# ===== Endpoints =====

@app.get("/health")
def health():
    return {"status": "ok"}

# 1) CATEGORIAS
@app.get("/api/categorias", response_model=List[Categoria])
def get_categorias(x_api_key: Optional[str] = Header(default=None)):
    check_key(x_api_key)
    return categorias

# 2) PRODUCTOS
@app.get("/api/productos", response_model=List[Producto])
def get_productos(categoria: int, x_api_key: Optional[str] = Header(default=None)):
    check_key(x_api_key)
    return [p for p in productos if p["idCategoria"] == categoria]

@app.get("/api/productos/{idProducto}", response_model=Producto)
def get_producto_detalle(idProducto: int, x_api_key: Optional[str] = Header(default=None)):
    check_key(x_api_key)
    p = find_producto(idProducto)
    if not p:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return p

# 3) CARRITO
@app.post("/api/carrito", response_model=Carrito, status_code=201)
def add_carrito(data: AddCarritoIn, x_api_key: Optional[str] = Header(default=None)):
    global seq_carrito, seq_item
    check_key(x_api_key)

    p = find_producto(data.idProducto)
    if not p:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    if data.cantidad > p["existencias"]:
        raise HTTPException(status_code=400, detail="No hay existencias suficientes")

    # Si el cliente no tiene carrito, crear uno
    carrito = None
    for c in carritos.values():
        if c["idCliente"] == data.idCliente:
            carrito = c
            break

    if carrito is None:
        carrito = {"idCarrito": seq_carrito, "idCliente": data.idCliente, "items": []}
        carritos[seq_carrito] = carrito
        seq_carrito += 1

    # Si ya existe el producto en el carrito, sumar cantidad
    for item in carrito["items"]:
        if item["idProducto"] == data.idProducto:
            nueva = item["cantidad"] + data.cantidad
            if nueva > p["existencias"]:
                raise HTTPException(status_code=400, detail="Cantidad excede existencias")
            item["cantidad"] = nueva
            item["subtotal"] = round(item["cantidad"] * item["precio"], 2)
            total = calcular_total(carrito["items"])
            return {"idCarrito": carrito["idCarrito"], "idCliente": carrito["idCliente"], "items": carrito["items"], "total": total}

    # Agregar nuevo item
    item = {
        "idItem": seq_item,
        "idProducto": p["id"],
        "nombre": p["nombre"],
        "precio": p["precio"],
        "cantidad": data.cantidad,
        "subtotal": round(p["precio"] * data.cantidad, 2)
    }
    seq_item += 1
    carrito["items"].append(item)

    total = calcular_total(carrito["items"])
    return {"idCarrito": carrito["idCarrito"], "idCliente": carrito["idCliente"], "items": carrito["items"], "total": total}

@app.get("/api/carrito/{idCarrito}", response_model=Carrito)
def get_carrito(idCarrito: int, x_api_key: Optional[str] = Header(default=None)):
    check_key(x_api_key)
    if idCarrito not in carritos:
        raise HTTPException(status_code=404, detail="Carrito no encontrado")
    c = carritos[idCarrito]
    total = calcular_total(c["items"])
    return {"idCarrito": c["idCarrito"], "idCliente": c["idCliente"], "items": c["items"], "total": total}

@app.put("/api/carrito/{idItem}", response_model=Carrito)
def update_item(idItem: int, data: UpdateCarritoIn, x_api_key: Optional[str] = Header(default=None)):
    check_key(x_api_key)

    # Buscar el item dentro de cualquier carrito
    for c in carritos.values():
        for item in c["items"]:
            if item["idItem"] == idItem:
                p = find_producto(item["idProducto"])
                if data.cantidad > p["existencias"]:
                    raise HTTPException(status_code=400, detail="No hay existencias suficientes")
                item["cantidad"] = data.cantidad
                item["subtotal"] = round(item["precio"] * item["cantidad"], 2)
                total = calcular_total(c["items"])
                return {"idCarrito": c["idCarrito"], "idCliente": c["idCliente"], "items": c["items"], "total": total}

    raise HTTPException(status_code=404, detail="Item no encontrado")

@app.delete("/api/carrito/{idItem}", status_code=204)
def delete_item(idItem: int, x_api_key: Optional[str] = Header(default=None)):
    check_key(x_api_key)
    for c in carritos.values():
        for i, item in enumerate(c["items"]):
            if item["idItem"] == idItem:
                c["items"].pop(i)
                return None
    raise HTTPException(status_code=404, detail="Item no encontrado")

# 4) PEDIDOS
@app.post("/api/pedidos", response_model=Pedido, status_code=201)
def confirmar_pedido(data: ConfirmarPedidoIn, x_api_key: Optional[str] = Header(default=None)):
    global seq_pedido
    check_key(x_api_key)

    if data.idCarrito not in carritos:
        raise HTTPException(status_code=404, detail="Carrito no encontrado")

    c = carritos[data.idCarrito]
    if len(c["items"]) == 0:
        raise HTTPException(status_code=400, detail="Carrito vacío")

    total = calcular_total(c["items"])
    pedido = {
        "idPedido": seq_pedido,
        "idCarrito": data.idCarrito,
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "total": total,
        "estatus": "CONFIRMADO"
    }
    pedidos[seq_pedido] = pedido
    seq_pedido += 1
    return pedido
