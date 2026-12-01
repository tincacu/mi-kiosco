import streamlit as st
import pandas as pd
import gspread

# 1. Configuración de la página
st.set_page_config(page_title="Control Inventario CAOS", page_icon="logo.jpg", layout="wide")

# Encabezado con logo
col_logo, col_titulo = st.columns([1, 5], vertical_alignment="center")
with col_logo:
    st.image("logo.jpg", width=110)
with col_titulo:
    st.title("CONTROL INVENTARIO CAOS")
    st.caption("by: tincacu | Gestión de Almacén y Kiosco en la Nube")

st.divider()

# 2. Control de Acceso (Modo Demo vs Modo Administrador)
if "es_admin" not in st.session_state:
    st.session_state.es_admin = False

with st.sidebar:
    st.header("🔐 Acceso al Sistema")
    if not st.session_state.es_admin:
        st.info("👀 **Modo Demo (Solo Lectura)**\n\nPuedes explorar y probar la app libremente, pero los cambios no modifican la base de datos real.")
        clave = st.text_input("Clave de Administrador:", type="password")
        if st.button("Desbloquear Edición", use_container_width=True):
            if clave == st.secrets["clave_admin"]:
                st.session_state.es_admin = True
                st.rerun()
            else:
                st.error("Clave incorrecta.")
    else:
        st.success("✅ **Modo Administrador Activo**\n\nTodos los cambios se guardan en vivo en Google Sheets.")
        if st.button("Cerrar Sesión", use_container_width=True):
            st.session_state.es_admin = False
            st.rerun()

# 3. Conexión a Google Sheets
@st.cache_resource
def conectar_sheets():
    cliente = gspread.service_account_from_dict(st.secrets["gcp_service_account"])
    hoja = cliente.open("Kiosco_Inventario").sheet1
    return hoja

hoja = conectar_sheets()

COLUMNAS_ESPERADAS = ["Nombre", "Categoria", "Costo", "Precio", "Stock", "Minimo"]

def cargar_datos():
    datos = hoja.get_all_records()
    if not datos:
        return pd.DataFrame(columns=COLUMNAS_ESPERADAS)
    df_temp = pd.DataFrame(datos)
    df_temp.columns = [str(c).strip() for c in df_temp.columns]
    return df_temp

df = cargar_datos()

# 4. Pestañas principales
tab1, tab2, tab3 = st.tabs(["💰 Caja Rápida (Vender)", "📦 Inventario y Precios", "➕ Agregar Producto"])

# --- PESTAÑA 1: VENDER ---
with tab1:
    st.subheader("Registrar Venta")
    if df.empty or "Nombre" not in df.columns:
        st.warning("No hay productos cargados todavía. Ve a 'Agregar Producto' para cargar el primero.")
    else:
        col1, col2 = st.columns([3, 1])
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
                if st.session_state.es_admin:
                    nuevo_stock = stock_actual - cantidad
                    celda = hoja.find(producto_sel)
                    hoja.update_cell(celda.row, 5, nuevo_stock)
                    st.success(f"✅ Venta registrada (${total:,.2f}). Stock actualizado a {stock_actual - cantidad} u.")
                    st.rerun()
                else:
                    st.warning(f"🔒 Modo Demo: Venta simulada de ${total:,.2f} (la base de datos real no fue modificada).")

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
            if st.session_state.es_admin:
                hoja.clear()
                hoja.update([df_editado.columns.values.tolist()] + df_editado.values.tolist())
                st.success("✅ Inventario actualizado en Google Sheets.")
                st.rerun()
            else:
                st.warning("🔒 Modo Demo: Cambios simulados en pantalla (no se guardaron en Google Sheets).")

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
                    st.success(f"✅ '{nombre}' agregado correctamente.")
                    st.rerun()
                else:
                    st.warning(f"🔒 Modo Demo: Alta simulada de '{nombre}' (no se guardó en Google Sheets).")
