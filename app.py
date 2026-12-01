import streamlit as st
import pandas as pd
import gspread

# 1. Configuración de la página
st.set_page_config(page_title="Control Inventario CAOS", page_icon="logo.jpg", layout="wide")

# Encabezado con logo
col_logo, col_titulo = st.columns((1, 5), vertical_alignment="center")
with col_logo:
    st.image("logo.jpg", width=110)
with col_titulo:
    st.title("CONTROL INVENTARIO CAOS")
    st.caption("by: tincacu | Gestión de Almacén y Kiosco en la Nube")

st.divider()

COLUMNAS_ESPERADAS = ["Nombre", "Categoria", "Costo", "Precio", "Stock", "Minimo"]

# Datos de prueba interactivos para visitantes (no afectan Google Sheets)
DATOS_DEMO = [
    {"Nombre": "Coca-Cola 2.25L", "Categoria": "Bebidas", "Costo": 2400.0, "Precio": 3200.0, "Stock": 24, "Minimo": 6},
    {"Nombre": "Alfajor Jorgito Chocolate", "Categoria": "Golosinas", "Costo": 650.0, "Precio": 1000.0, "Stock": 35, "Minimo": 10},
    {"Nombre": "Yerba Mate Playadito 1kg", "Categoria": "Almacén", "Costo": 3100.0, "Precio": 4100.0, "Stock": 4, "Minimo": 5},
    {"Nombre": "Fernet Branca 750ml", "Categoria": "Bebidas", "Costo": 9800.0, "Precio": 12500.0, "Stock": 8, "Minimo": 3},
    {"Nombre": "Papas Lays Clásicas 134g", "Categoria": "Golosinas", "Costo": 1800.0, "Precio": 2500.0, "Stock": 12, "Minimo": 4},
    {"Nombre": "Lavandina Ayudín 1L", "Categoria": "Limpieza", "Costo": 950.0, "Precio": 1400.0, "Stock": 2, "Minimo": 5},
]

# 2. Control de Acceso (Modo Demo Interactivo vs Modo Administrador)
if "es_admin" not in st.session_state:
    st.session_state.es_admin = False

if "df_demo" not in st.session_state:
    st.session_state.df_demo = pd.DataFrame(DATOS_DEMO)

with st.sidebar:
    st.header("🔐 Acceso al Sistema")
    if not st.session_state.es_admin:
        st.info("👀 **Modo Demo Interactivo**\n\nPuedes vender, editar precios y agregar productos de prueba en tiempo real. Los cambios son temporales y no afectan la base de datos real.")
        clave = st.text_input("Clave de Administrador:", type="password")
        if st.button("Entrar como Admin", use_container_width=True):
            if clave == st.secrets["clave_admin"]:
                st.session_state.es_admin = True
                st.rerun()
            else:
                st.error("Clave incorrecta.")
        if st.button("Reiniciar Datos Demo", use_container_width=True):
            st.session_state.df_demo = pd.DataFrame(DATOS_DEMO)
            st.rerun()
    else:
        st.success("✅ **Modo Administrador Activo**\n\nConectado en vivo a Google Sheets (`Kiosco_Inventario`).")
        if st.button("Cerrar Sesión", use_container_width=True):
            st.session_state.es_admin = False
            st.rerun()

# 3. Carga de datos según el modo
@st.cache_resource
def conectar_sheets():
    cliente = gspread.service_account_from_dict(st.secrets["gcp_service_account"])
    return cliente.open("Kiosco_Inventario").sheet1

if st.session_state.es_admin:
    hoja = conectar_sheets()
    datos = hoja.get_all_records()
    if not datos:
        df = pd.DataFrame(columns=COLUMNAS_ESPERADAS)
    else:
        df = pd.DataFrame(datos)
        df.columns = [str(c).strip() for c in df.columns]
else:
    df = st.session_state.df_demo.copy()

# 4. Pestañas principales
tab1, tab2, tab3 = st.tabs(["💰 Caja Rápida (Vender)", "📦 Inventario y Precios", "➕ Agregar Producto"])

# --- PESTAÑA 1: VENDER ---
with tab1:
    st.subheader("Registrar Venta")
    if df.empty or "Nombre" not in df.columns:
        st.warning("No hay productos cargados todavía. Ve a 'Agregar Producto' para cargar el primero.")
    else:
        col1, col2 = st.columns((3, 1))
        with col1:
            producto_sel = st.selectbox("Buscar producto:", df["Nombre"].tolist())
        with col2:
            cantidad = st.number_input("Cantidad:", min_value=1, value=1, step=1)

        fila_prod = df[df["Nombre"] == producto_sel].iloc[0]
        precio_unit = float(fila_prod["Precio"])
        stock_actual = int(fila_prod["Stock"])
        total = precio_unit * cantidad

        st.metric(label="Total a Cobrar", value=f"${total:,.2f}", delta=f"Stock disponible: {stock_actual} u.")

        if st.button("Confirmar Venta", type="primary"):
            if cantidad > stock_actual:
                st.error("❌ No hay suficiente stock para realizar esta venta.")
            else:
                nuevo_stock = stock_actual - cantidad
                if st.session_state.es_admin:
                    celda = hoja.find(producto_sel)
                    hoja.update_cell(celda.row, 5, nuevo_stock)
                    st.success(f"✅ Venta real registrada (${total:,.2f}). Stock actualizado a {nuevo_stock} u.")
                    st.rerun()
                else:
                    st.session_state.df_demo.loc[st.session_state.df_demo["Nombre"] == producto_sel, "Stock"] = nuevo_stock
                    st.success(f"✅ [Demo] Venta registrada (${total:,.2f}). El stock bajó a {nuevo_stock} u.")
                    st.rerun()

# --- PESTAÑA 2: INVENTARIO Y EDICIÓN RÁPIDA ---
with tab2:
    st.subheader("Control de Stock y Precios")
    if df.empty:
        st.info("El inventario está vacío. Agrega productos desde la pestaña 'Agregar Producto'.")
    else:
        bajo_stock = df[pd.to_numeric(df["Stock"], errors="coerce") <= pd.to_numeric(df["Minimo"], errors="coerce")]
        if not bajo_stock.empty:
            st.error(f"⚠️ Atención: Hay {len(bajo_stock)} producto(s) con stock bajo o agotado.")
            st.dataframe(bajo_stock[["Nombre", "Stock", "Minimo"]], hide_index=True)

        st.write("Puedes editar precios o cantidades directamente en la tabla:")
        df_editado = st.data_editor(df, num_rows="dynamic", use_container_width=True)

        if st.button("Guardar Cambios en la Tabla"):
            # Eliminar filas completamente vacías o sin nombre y reemplazar NaN por vacío
            df_limpio = df_editado.dropna(subset=["Nombre"]).copy()
            df_limpio = df_limpio[df_limpio["Nombre"].astype(str).str.strip() != ""]
            df_limpio = df_limpio.fillna("")
            if st.session_state.es_admin:
                hoja.clear()
                hoja.update([df_limpio.columns.values.tolist()] + df_limpio.values.tolist())
                st.success("✅ Inventario real actualizado en Google Sheets.")
                st.rerun()
            else:
                st.session_state.df_demo = df_limpio
                st.success("✅ [Demo] Tabla actualizada en memoria temporal.")
                st.rerun()
            else:
                st.session_state.df_demo = df_editado
                st.success("✅ [Demo] Tabla actualizada en memoria temporal.")
                st.rerun()

# --- PESTAÑA 3: AGREGAR PRODUCTO NUEVO ---
with tab3:
    st.subheader("Alta de Producto Nuevo")
    with st.form("form_nuevo"):
        nombre = st.text_input("Nombre del producto (ej. Alfajor Jorgito)")
        categoria = st.selectbox("Categoría", ["Bebidas", "Almacén", "Golosinas", "Cigarrillos", "Limpieza", "Otros"])
        c1, c2, c3, c4 = st.columns(4)
        costo = c1.number_input("Costo ($)", min_value=0.0, step=10.0)
        precio = c2.number_input("Precio Venta ($)", min_value=0.0, step=10.0)
        stock = c3.number_input("Stock Inicial", min_value=0, step=1)
        minimo = c4.number_input("Stock Mínimo", min_value=1, value=5, step=1)

        enviado = st.form_submit_button("Guardar Producto")
        if enviado:
            if nombre.strip() == "":
                st.error("El nombre del producto es obligatorio.")
            elif not df.empty and nombre in df["Nombre"].values:
                st.error("Ese producto ya existe en el inventario.")
            else:
                if st.session_state.es_admin:
                    if df.empty and hoja.row_count > 0 and not hoja.row_values(1):
                        hoja.append_row(COLUMNAS_ESPERADAS)
                    hoja.append_row([nombre, categoria, costo, precio, stock, minimo])
                    st.success(f"✅ '{nombre}' agregado a Google Sheets.")
                    st.rerun()
                else:
                    nueva_fila = pd.DataFrame([{"Nombre": nombre, "Categoria": categoria, "Costo": costo, "Precio": precio, "Stock": stock, "Minimo": minimo}])
                    st.session_state.df_demo = pd.concat([st.session_state.df_demo, nueva_fila], ignore_index=True)
                    st.success(f"✅ [Demo] '{nombre}' agregado al inventario de prueba.")
                    st.rerun()
