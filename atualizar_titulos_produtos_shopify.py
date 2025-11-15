import os
import shopify
import pandas as pd
import time
import sys

# --- CONFIGURAÇÕES OBRIGATÓRIAS ---
EXCEL_FILENAME = 'produtos_traduzidos_com_sku.xlsx' # <<< O nome do arquivo de entrada

# Coloque os nomes EXATOS das colunas da sua planilha
SOURCE_NAME_COLUMN = 'nome_produto_pt'  # <<< MUDANÇA: Coluna com o nome ATUAL em PT-BR
NEW_NAME_COLUMN = 'nome_traduzido_en'   # Coluna com o novo título em Inglês

# --- MODO DE SEGURANÇA (DRY-RUN) ---
# True = Apenas simula. NÃO faz nenhuma alteração.
# False = Roda de verdade. FAZ as alterações na loja.
DRY_RUN = True 

# --- Configurações da Loja ---
SHOPIFY_STORE_URL = 'https://m0hehx-ut.myshopify.com'
ADMIN_API_ACCESS_TOKEN = os.environ.get('SHOPIFY_ADMIN_API_ACCESS_TOKEN')
API_VERSION = '2024-04'

def setup_shopify_session():
    """
    Configura e ativa a sessão da API do Shopify com debug de conexão.
    """
    print(f"Tentando conectar à loja: {SHOPIFY_STORE_URL}...")
    try:
        if not ADMIN_API_ACCESS_TOKEN:
            raise ValueError("ADMIN_API_ACCESS_TOKEN não está configurado. Por favor, defina a variável de ambiente 'SHOPIFY_ADMIN_API_ACCESS_TOKEN'.")

        shop_url = f"{SHOPIFY_STORE_URL.replace('https://', '')}/admin"
        shopify.ShopifyResource.set_site(f"https://{shop_url}")
        shopify.ShopifyResource.set_headers({'X-Shopify-Access-Token': ADMIN_API_ACCESS_TOKEN})
        shopify.ShopifyResource.set_version(API_VERSION)
        
        shopify.Shop.current() # Teste de conexão
        
        print(f"Conectado com sucesso à loja!")
        print("-" * 40)
    except Exception as e:
        print("\n" + "="*50)
        print(" ERRO CRÍTICO NA CONEXÃO COM O SHOPIFY")
        print("="*50)
        print(f"Detalhe do erro: {e}")
        if "401" in str(e):
            print("\nCausa provável: 'ADMIN_API_ACCESS_TOKEN' inválido ou sem permissão.")
        elif "404" in str(e):
             print("\nCausa provável: 'SHOPIFY_STORE_URL' não encontrada.")
        print("Script abortado.\n")
        return False
    return True

def load_translation_data():
    """
    Carrega os dados da planilha Excel.
    """
    print(f"Carregando planilha: '{EXCEL_FILENAME}'...")
    try:
        df = pd.read_excel(EXCEL_FILENAME)
    except FileNotFoundError:
        print(f"ERRO: Arquivo '{EXCEL_FILENAME}' não encontrado.")
        print("Verifique se o nome do arquivo está correto e na mesma pasta.")
        return None
    except Exception as e:
        print(f"ERRO ao ler o arquivo Excel: {e}")
        return None

    # Verifica se as colunas necessárias existem
    if SOURCE_NAME_COLUMN not in df.columns or NEW_NAME_COLUMN not in df.columns:
        print(f"ERRO: A planilha DEVE conter as colunas '{SOURCE_NAME_COLUMN}' e '{NEW_NAME_COLUMN}'.")
        print(f"Colunas encontradas: {list(df.columns)}")
        return None
        
    # Limpa os dados
    df = df[[SOURCE_NAME_COLUMN, NEW_NAME_COLUMN]].copy()
    df.dropna(subset=[SOURCE_NAME_COLUMN, NEW_NAME_COLUMN], inplace=True)
    df[SOURCE_NAME_COLUMN] = df[SOURCE_NAME_COLUMN].astype(str).str.strip()
    df[NEW_NAME_COLUMN] = df[NEW_NAME_COLUMN].astype(str).str.strip()
    
    # Remove duplicados, mantendo o último
    df.drop_duplicates(subset=[SOURCE_NAME_COLUMN], keep='last', inplace=True)
    
    tasks = df.to_dict('records')
    print(f"Encontradas {len(tasks)} tarefas de tradução na planilha.")
    print("-" * 40)
    return tasks

def build_product_title_map():
    """
    Busca TODOS os produtos e cria um mapa de {product.title -> objeto_produto}.
    """
    print("Construindo mapa de Títulos de Produto da loja (isso PODE demorar)...")
    title_map = {}
    products_processed = 0
    try:
        # Otimizado: Só precisamos do id e do title
        page = shopify.Product.find(limit=250, fields="id,title")
        while True:
            for product in page:
                products_processed += 1
                if product.title:
                    # A chave do mapa é o título do produto, com 'strip'
                    title_map[product.title.strip()] = product 
            
            if not page.has_next_page():
                break
                
            print(f"Processados {products_processed} produtos... buscando mais...")
            page = page.next_page()

    except Exception as e:
        print(f"Erro ao construir o mapa de Títulos: {e}")
        return None
        
    print(f"Mapa construído! {len(title_map)} Títulos únicos encontrados em {products_processed} produtos.")
    print("-" * 40)
    return title_map

def main():
    if DRY_RUN:
        print("\n" + "="*50)
        print(" ATENÇÃO: RODANDO EM MODO DRY-RUN (SIMULAÇÃO)")
        print(" Nenhuma alteração real será feita na loja.")
        print("="*50 + "\n")
    else:
        print("\n" + "="*50)
        print(" ATENÇÃO: RODANDO EM MODO LIVE (REAL)")
        print(" Alterações serão salvas na loja!")
        print("="*50 + "\n")

    if not setup_shopify_session():
        return

    tasks = load_translation_data()
    if tasks is None:
        return
        
    title_map = build_product_title_map()
    if title_map is None:
        return

    # Contadores
    updated = 0
    skipped = 0
    not_found = 0
    
    not_found_rows = []

    print("Iniciando processo de atualização de títulos...")

    for task in tasks:
        source_name = task[SOURCE_NAME_COLUMN] # Nome em PT-BR
        new_title = task[NEW_NAME_COLUMN]     # Nome em EN

        if not source_name or not new_title:
            continue

        # 1. Encontra o produto no mapa
        product = title_map.get(source_name)

        if not product:
            print(f"[FALHA] Título: '{source_name}' - NÃO ENCONTRADO na loja.")
            not_found += 1
            not_found_rows.append(task)
            continue
            
        old_title = product.title # Pega o título original (com 'strip' já foi feito na chave)

        # 2. Verifica se a atualização é necessária
        if old_title == new_title:
            print(f"[PULADO] Título: '{source_name}' (Prod ID: {product.id}) - Título já está correto.")
            skipped += 1
            continue

        # 3. Se necessário, atualiza
        print(f"[ATUALIZAR] Título: '{source_name}' (Prod ID: {product.id})")
        print(f"    DE:   '{old_title}'")
        print(f"    PARA: '{new_title}'")
        
        updated += 1

        if not DRY_RUN:
            try:
                product.title = new_title
                product.save()
                
                if product.errors:
                    print(f"    -> ERRO AO SALVAR: {product.errors.full_messages()}")
                    updated -= 1 # Reverte a contagem
                else:
                    print("    -> [LIVE] SUCESSO! Título atualizado.")
                
                time.sleep(0.6) # Pausa da API
                
            except Exception as e:
                print(f"    -> ERRO CRÍTICO AO SALVAR: {e}")
                updated -= 1 

        else:
            print("    -> [DRY-RUN] Simulação. Nenhuma alteração feita.")
            
    # --- Bloco para salvar a planilha de Títulos não encontrados ---
    if not_found_rows:
        output_filename = "produtos_traduzidos_com_nome_2.xlsx" # Novo nome do arquivo de erro
        print("\n" + "="*50)
        print(f"Salvando {len(not_found_rows)} Títulos não encontrados em '{output_filename}'...")
        try:
            df_not_found = pd.DataFrame(not_found_rows)
            original_columns = list(tasks[0].keys())
            df_not_found = df_not_found[original_columns]
            
            df_not_found.to_excel(output_filename, index=False)
            print(f"Planilha '{output_filename}' salva com sucesso.")
        except Exception as e:
            print(f"ERRO AO SALVAR A PLANILHA de Títulos não encontrados: {e}")
            
    # --- Relatório Final ---
    print("\n" + "="*50)
    print(" ATUALIZAÇÃO CONCLUÍDA")
    print("="*50)
    print(f"Modo de Execução: {'DRY-RUN (Simulação)' if DRY_RUN else 'LIVE (REAL)'}")
    print(f"Tarefas na planilha: {len(tasks)}")
    print(f"Produtos Atualizados: {updated}")
    print(f"Produtos Pulados (já corretos): {skipped}")
    print(f"Títulos não encontrados na loja: {not_found} (salvos em '{output_filename}')")
    print("\n--- Script Finalizado ---")

if __name__ == "__main__":
    main()