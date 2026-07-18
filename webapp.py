import streamlit as st
import pandas as pd
import io
import os
import subprocess
import sys
from scraper import verify_documents

# Configuración de página
st.set_page_config(
    page_title="Verificador RCA",
    page_icon="🎓",
    layout="centered"
)

# --- INSTALACIÓN AUTOMÁTICA EN LA NUBE ---
@st.cache_resource
def install_playwright():
    """Esta función se asegura de que el navegador esté instalado en el servidor web (Streamlit Cloud)."""
    try:
        # Intentar instalar dependencias del SO y el navegador (útil para Streamlit Cloud)
        os.system("playwright install chromium")
        os.system("playwright install-deps")
    except Exception as e:
        st.warning(f"Aviso de instalación: {e}")
        
install_playwright()
# ----------------------------------------

# CSS Personalizado para que se vea moderno
st.markdown("""
<style>
    .main {background-color: #f8f9fa;}
    .stButton>button {
        width: 100%;
        border-radius: 8px;
        height: 50px;
        background-color: #0066cc;
        color: white;
        font-weight: bold;
    }
    .stButton>button:hover {background-color: #0052a3;}
    .resumen-box {
        padding: 20px;
        border-radius: 10px;
        background: white;
        color: black;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        margin-bottom: 20px;
    }
    .resumen-box h3, .resumen-box p {
        color: black;
    }
</style>
""", unsafe_allow_html=True)

st.title("🎓 Verificador Automático de Matrículas RCA")
st.write("Sube tu archivo de Excel con los números de documento y la aplicación consultará el estado de matrícula de cada uno automáticamente.")

uploaded_file = st.file_uploader("Arrastra y suelta tu archivo Excel (.xlsx)", type=["xlsx", "xls"])

if uploaded_file is not None:
    try:
        # Leer Excel en memoria
        df = pd.read_excel(uploaded_file)
        df.columns = df.columns.str.strip()
        
        # Adivinar columna
        col_nombre = df.columns[0]
        posibles = ["documento", "identificación", "identificacion", "cedula", "cc"]
        for col in df.columns:
            if str(col).lower() in posibles:
                col_nombre = col
                break
                
        documentos = df[col_nombre].dropna().astype(str).tolist()
        documentos = [doc.split('.')[0] for doc in documentos]
        
        st.success(f"¡Archivo leído! Se encontraron **{len(documentos)}** documentos a verificar en la columna '{col_nombre}'.")
        
        if st.button("🚀 Iniciar Verificación"):
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            # Wrapper para el callback
            def st_callback(actual, total):
                progress_bar.progress(actual / total)
                status_text.text(f"Procesando {actual} de {total} documentos...")
                
            # Ejecutar el scraper (lo importamos del archivo original)
            with st.spinner("Conectando con la universidad e iniciando consultas invisibles..."):
                resultados = verify_documents(documentos, progress_callback=st_callback)
                
            status_text.text("¡Consulta terminada! Generando reporte final...")
            
            # Procesar Resultados
            results_df = pd.DataFrame(resultados)
            
            # Calcular resumen
            pagadas = len(results_df[results_df['Estado'] == 'Pagada'])
            no_pagadas = len(results_df[results_df['Estado'] == 'Generada no pagada'])
            no_generadas = len(results_df[results_df['Estado'].isin(['No generada', 'Generada (Revisar manual)'])])
            errores = len(results_df[results_df['Estado'] == 'Error'])
            
            # Mostrar resumen bonito
            st.markdown(f"""
            <div class="resumen-box">
                <h3 style="margin-top:0;">📊 Resumen de Resultados</h3>
                <p>✅ <b>Pagadas:</b> {pagadas}</p>
                <p>⚠️ <b>Generadas pero NO pagadas:</b> {no_pagadas}</p>
                <p>❌ <b>No generadas:</b> {no_generadas}</p>
                <p>❓ <b>Fallidas/Errores:</b> {errores}</p>
            </div>
            """, unsafe_allow_html=True)
            
            # Unir datos
            df[col_nombre] = df[col_nombre].astype(str).str.split('.').str[0]
            final_df = pd.merge(df, results_df, left_on=col_nombre, right_on='Documento', how='left')
            
            # Crear archivo en memoria (BytesIO) para descargar
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                final_df.to_excel(writer, sheet_name='Todos los datos', index=False)
                final_df[final_df['Estado'] == 'Pagada'].to_excel(writer, sheet_name='Pagaron', index=False)
                final_df[final_df['Estado'] == 'Generada no pagada'].to_excel(writer, sheet_name='No han pagado', index=False)
                final_df[final_df['Estado'].isin(['No generada', 'Generada (Revisar manual)'])].to_excel(writer, sheet_name='Generar Matricula', index=False)
                if errores > 0:
                    final_df[final_df['Estado'] == 'Error'].to_excel(writer, sheet_name='Errores', index=False)
                    
            output.seek(0)
            
            # Botón de Descarga
            nombre_salida = uploaded_file.name.replace(".xlsx", "_Resultados.xlsx").replace(".xls", "_Resultados.xls")
            st.download_button(
                label="📥 DESCARGAR EXCEL DE RESULTADOS",
                data=output,
                file_name=nombre_salida,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
            
    except Exception as e:
        st.error(f"Error procesando el archivo: {e}")
