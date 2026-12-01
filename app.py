import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials

# Configuración de la página
st.set_page_config(page_title="Control Inventario CAOS", page_icon="logo.jpg", layout="wide")

# Encabezado prolijo: logo a la izquierda y título a la derecha ocupando todo el ancho
col_logo, col_titulo = st.columns([1, 5], vertical_alignment="center")
with col_logo:
    st.image("logo.jpg", width=110)
with col_titulo:
    st.title("CONTROL INVENTARIO CAOS")
    st.caption("by: tincacu | Rivadavia esq. Sarmiento")

st.divider()


# --- CONEXIÓN A GOOGLE SHEETS ---
@st.cache_resource
def conectar_sheets():
    cliente = gspread.service_account_from_dict(st.secrets["gcp_service_account"])
    hoja = cliente.open("Kiosco_Inventario").sheet1
    return hoja

hoja = conectar_sheets()


def cargar_inventario():
    datos = hoja.get_all_records()
    if not datos:
        return pd.DataFrame(columns=["Nombre", "Categoria", "Costo", "Precio", "Stock", "Minimo"])
    return pd.DataFrame(datos)

def guardar_inventario(df):
    hoja.clear()
    datos_a_subir = [df.columns.values.tolist()] + df.values.tolist()
    hoja.update(datos_a_subir)

# Cargamos los datos desde Google Sheets
df_inventario = cargar_inventario()

# --- PESTAÑAS PRINCIPALES ---
tab_caja, tab_stock, tab_cargar = st.tabs(["💵 Caja Rápida", "📦 Control de Stock", "➕ Cargar Mercadería"])

# ==========================================
# PESTAÑA 1: CAJA RÁPIDA (VENTAS POR NOMBRE)
# ==========================================
with tab_caja:
    st.subheader("Registrar Venta")
    
    if df_inventario.empty:
        st.warning("No hay productos cargados. Ve a la pestaña 'Cargar Mercadería'.")
    else:
        col1, col2 = st.columns(2)
        with col1:
            producto_elegido = st.selectbox("Buscar producto por nombre:", df_inventario["Nombre"].tolist())
        with col2:
            cantidad_venta = st.number_input("Cantidad:", min_value=1, value=1, step=1)

        fila = df_inventario[df_inventario["Nombre"] == producto_elegido].iloc[0]
        precio_unitario = float(fila["Precio"])
        stock_actual = int(fila["Stock"])
        subtotal = precio_unitario * cantidad_venta

        st.info(f"Precio unitario: **${precio_unitario:,.2f}** | Stock disponible: **{stock_actual} unid.** | **Total a cobrar: ${subtotal:,.2f}**")

        if st.button("✅ Confirmar Venta y Descontar Stock", type="primary"):
            if stock_actual >= cantidad_venta:
                idx = df_inventario[df_inventario["Nombre"] == producto_elegido].index[0]
                df_inventario.at[idx, "Stock"] = stock_actual - cantidad_venta
                guardar_inventario(df_inventario)
                st.success(f"¡Venta cobrada! Total: ${subtotal:,.2f}. Nuevo stock: {stock_actual - cantidad_venta}.")
                st.rerun()
            else:
                st.error(f"❌ No alcanza el stock. Solo quedan {stock_actual} unidades.")

# ==========================================
# PESTAÑA 2: VER, FILTRAR Y EDITAR INVENTARIO
# ==========================================
with tab_stock:
    st.subheader("Inventario en Google Sheets")
    
    bajo_stock = df_inventario[df_inventario["Stock"] <= df_inventario["Minimo"]]
    if not bajo_stock.empty:
        st.warning(f"⚠️ Atención: Tienes {len(bajo_stock)} producto(s) con stock bajo para pedir:")
        st.dataframe(bajo_stock[["Nombre", "Categoria", "Stock", "Minimo"]], use_container_width=True, hide_index=True)

    st.divider()
    
    categorias = ["Todas"] + sorted(df_inventario["Categoria"].astype(str).unique().tolist())
    cat_filtro = st.selectbox("Filtrar por categoría:", categorias)
    
    if cat_filtro != "Todas":
        df_mostrar = df_inventario[df_inventario["Categoria"] == cat_filtro]
    else:
        df_mostrar = df_inventario

    st.write("💡 *Tip: Haz doble clic en cualquier celda para modificar precios o stock, y luego presiona 'Guardar Cambios'.*")
    
    df_editado = st.data_editor(df_mostrar, use_container_width=True, hide_index=True)
    
    if st.button("💾 Guardar Cambios en la Nube"):
        df_inventario.update(df_editado)
        guardar_inventario(df_inventario)
        st.success("¡Cambios sincronizados con Google Sheets!")
        st.rerun()

# ==========================================
# PESTAÑA 3: CARGAR NUEVO PRODUCTO O SUMAR STOCK
# ==========================================
with tab_cargar:
    st.subheader("Alta de Producto / Ingreso de Mercadería")
    
    with st.form("form_producto", clear_on_submit=True):
        nombre = st.text_input("Nombre del producto (ej. Azúcar Ledesma 1kg)").strip().capitalize()
        categoria = st.selectbox("Categoría:", ["Almacén", "Bebidas", "Golosinas", "Lácteos", "Limpieza", "Fiambres", "Cigarrillos", "Otros"])
        
        col_a, col_b = st.columns(2)
        with col_a:
            costo = st.number_input("Precio de Costo ($)", min_value=0.0, step=50.0)
            stock = st.number_input("Cantidad que ingresa", min_value=1, value=1, step=1)
        with col_b:
            precio = st.number_input("Precio de Venta ($)", min_value=0.0, step=50.0)
            minimo = st.number_input("Avisar cuando queden menos de:", min_value=1, value=3, step=1)
            
        enviado = st.form_submit_button("➕ Guardar Producto")
        
        if enviado:
            if not nombre:
                st.error("Por favor, escribe el nombre del producto.")
            elif nombre in df_inventario["Nombre"].values:
                idx = df_inventario[df_inventario["Nombre"] == nombre].index[0]
                df_inventario.at[idx, "Stock"] += stock
                if costo > 0:
                    df_inventario.at[idx, "Costo"] = costo
                if precio > 0:
                    df_inventario.at[idx, "Precio"] = precio
                guardar_inventario(df_inventario)
                st.success(f"El producto '{nombre}' ya existía: se sumaron {stock} unidades y se actualizaron los precios.")
                st.rerun()
            else:
                nuevo = pd.DataFrame([{
                    "Nombre": nombre,
                    "Categoria": categoria,
                    "Costo": costo,
                    "Precio": precio,
                    "Stock": stock,
                    "Minimo": minimo
                }])
                df_inventario = pd.concat([df_inventario, nuevo], ignore_index=True)
                guardar_inventario(df_inventario)
                st.success(f"¡'{nombre}' agregado y guardado en Google Sheets!")
                st.rerun()
