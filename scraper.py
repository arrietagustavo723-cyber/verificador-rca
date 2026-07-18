from playwright.sync_api import sync_playwright
import time

def verify_documents(documents, progress_callback=None):
    results = []
    
    with sync_playwright() as p:
        # Iniciamos el navegador. headless=True para que no se vea, 
        # pero False puede ayudar a ver qué está pasando si hay errores.
        # Se deja en True para que sea silencioso.
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        
        for i, doc in enumerate(documents):
            try:
                # 1. Ir a la página
                page.goto("https://rca.unad.edu.co/moodle/servicios/inicio.php")
                
                # 2. Llenar el número de identificación (suele ser el primer input de texto)
                inputs = page.locator("input[type='text'], input:not([type='hidden']):not([type='button']):not([type='submit'])").all()
                if inputs:
                    inputs[0].fill(doc)
                else:
                    page.locator("input").first.fill(doc)
                
                # 3. Llenar selects (Trámite y Período)
                selects = page.locator("select").all()
                if len(selects) >= 2:
                    selects[0].select_option(label="Reimprimir de Factura de Matricula")
                    selects[1].select_option(label="2026 II PERIODO 16-04")
                
                # 4. Click en Consultar
                consultar_btn = page.locator("button:has-text('Consultar'), input[value='Consultar'], input:has-text('Consultar')")
                if consultar_btn.count() > 0:
                    consultar_btn.first.click()
                else:
                    # Si no encuentra por texto, busca el primer botón
                    page.locator("button, input[type='submit']").first.click()
                
                # Esperar a que cargue la respuesta
                page.wait_for_timeout(3000) 
                
                # 5. Analizar el resultado
                texto_pagina = page.locator("body").inner_text().lower()
                estado = "Desconocido"
                
                # Buscamos el botón verde "Generar"
                generar_btn = page.locator("button:has-text('Generar'), input[value='Generar']")
                
                if generar_btn.count() > 0:
                    estado = "Generada no pagada"
                elif "ya fue pagada" in texto_pagina or "pagada" in texto_pagina or "pago realizado" in texto_pagina:
                    estado = "Pagada"
                elif "no se encuentran datos" in texto_pagina or "no encontrada" in texto_pagina:
                    estado = "No generada"
                elif "se ha encontrado la factura" in texto_pagina:
                    # Si la encontró pero no está el botón generar, tal vez ya está pagada o hay otro botón
                    estado = "Generada (Revisar botón manual)"
                else:
                    estado = "No generada"
                
                results.append({"Documento": doc, "Estado": estado})
                
            except Exception as e:
                print(f"Error procesando {doc}: {e}")
                results.append({"Documento": doc, "Estado": "Error en consulta"})
                
            # Actualizar barra de progreso
            if progress_callback:
                progress_callback(i + 1, len(documents))
                
        browser.close()
        
    return results
