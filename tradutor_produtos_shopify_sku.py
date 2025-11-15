import os
import requests
import pandas as pd
import google.generativeai as genai
import time
import json
from dotenv import load_dotenv

# Carrega as variáveis de ambiente do arquivo .env
load_dotenv()

# --- Configurações ---
SHOPIFY_STORE_URL = os.getenv("SHOPIFY_STORE_URL")
SHOPIFY_API_TOKEN = os.getenv("SHOPIFY_API_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Configura a API do Gemini
genai.configure(api_key=GEMINI_API_KEY)
gemini_model = genai.GenerativeModel('gemini-2.5-flash-lite')

def get_all_shopify_products():
    """
    Recupera todos os produtos da loja Shopify, lidando com paginação.
    """
    products = []
    # Endpoint da API para buscar produtos
    url = f"{SHOPIFY_STORE_URL}/admin/api/2024-07/products.json?limit=250"
    headers = {
        "X-Shopify-Access-Token": SHOPIFY_API_TOKEN
    }
    
    while url:
        try:
            response = requests.get(url, headers=headers)
            response.raise_for_status()  # Lança um erro para respostas ruins (4xx ou 5xx)
            
            data = response.json()
            products.extend(data.get('products', []))
            
            # Lida com a paginação da API da Shopify
            if 'Link' in response.headers:
                links = requests.utils.parse_header_links(response.headers['Link'])
                url = None
                for link in links:
                    if link.get('rel') == 'next':
                        url = link.get('url')
            else:
                url = None
        except requests.exceptions.RequestException as e:
            print(f"Erro ao acessar a API da Shopify: {e}")
            return []

    print(f"Total de {len(products)} produtos encontrados.")
    return products

def translate_product_with_gemini(product_name):
    """
    Traduz o nome de um produto e gera um slug usando a API do Gemini.
    Implementa um sistema de retentativas com espera em caso de erro de limite de taxa.
    """
    # Define o número máximo de tentativas
    max_retries = 3
    retry_count = 0
    
    while retry_count < max_retries:
        try:
            # Prompt otimizado para retornar um JSON estruturado
            prompt = f"""
            Translate the following Brazilian Portuguese product title to English for an e-commerce store.
            Also, create a URL-friendly slug from the new English title.
            The response must be a valid JSON object with two keys: "translated_name" and "translated_slug".
            If the name is already in English,keep the name and the Slug.

            Original Title: "{product_name}"
            """
            
            response = gemini_model.generate_content(prompt)
            # Limpa a resposta para garantir que seja um JSON válido
            json_response_text = response.text.strip().replace("```json", "").replace("```", "")
            translated_data = json.loads(json_response_text)
            return translated_data # Se der certo, retorna o resultado e sai da função
            
        except Exception as e:
            # Verifica se o erro é de limite de taxa (429)
            if "429" in str(e) and "quota" in str(e):
                retry_count += 1
                wait_time = 60 # Define um tempo de espera padrão e seguro de 1 minuto
                print(f"  -> Limite da API atingido. O script vai esperar {wait_time} segundos (Tentativa {retry_count}/{max_retries})...")
                time.sleep(wait_time)
            else:
                # Se for outro tipo de erro, não adianta tentar de novo
                print(f"Erro inesperado ao traduzir '{product_name}': {e}")
                return {"translated_name": "ERROR_UNEXPECTED", "translated_slug": "ERROR_UNEXPECTED"}

    # Se todas as tentativas falharem
    print(f"Não foi possível traduzir '{product_name}' após {max_retries} tentativas.")
    return {"translated_name": "ERROR_RATE_LIMIT", "translated_slug": "ERROR_RATE_LIMIT"}

def main():
    """
    Função principal que orquestra o processo de tradução.
    """
    print("Iniciando o processo de tradução de produtos...")
    shopify_products = get_all_shopify_products()
    
    if not shopify_products:
        print("Nenhum produto encontrado ou erro na API. Encerrando.")
        return
        
    results = []
    
    for product in shopify_products:
        original_name = product.get('title')
        original_slug = product.get('handle')
        
        # --- MODIFICAÇÃO AQUI ---
        # Pega o SKU do primeiro variante do produto.
        # Adiciona 'N/A' (Não Aplicável) se não houver variantes ou SKU.
        variants = product.get('variants', [])
        sku = variants[0].get('sku', 'N/A') if variants else 'N/A'
        
        print(f"Traduzindo: '{original_name}' (SKU: {sku})...")
        
        translated_info = translate_product_with_gemini(original_name)
        
        # --- MODIFICAÇÃO AQUI ---
        # Ajusta a estrutura do dicionário para a nova planilha
        results.append({
            'sku': sku,
            'nome_produto_pt': original_name,
            'nome_traduzido_en': translated_info.get('translated_name'),
            'slug_original_pt': original_slug,
            'slug_traduzida_en': translated_info.get('translated_slug')
        })
        
        # Pausa para não sobrecarregar as APIs
        time.sleep(10) 
         
    # Cria um DataFrame do Pandas com os resultados
    df = pd.DataFrame(results)
    
    # Exporta para um arquivo Excel
    output_filename = 'produtos_traduzidos_com_sku.xlsx'
    df.to_excel(output_filename, index=False)
    
    print(f"\nProcesso finalizado com sucesso!")
    print(f"Planilha '{output_filename}' criada com todos os dados.")

if __name__ == "__main__":
    main()