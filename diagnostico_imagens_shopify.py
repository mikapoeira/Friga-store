import os
import shopify
import time
from google.api_core import exceptions as shopify_exceptions # Re-usando o alias do script anterior

# --- Configurações da Loja ---
# ATENÇÃO: É uma péssima prática deixar chaves no código.
# Considere usar 'python-dotenv' como no seu outro script.
SHOPIFY_STORE_URL = os.environ.get('SHOPIFY_STORE_URL')
ADMIN_API_ACCESS_TOKEN = os.environ.get('ADMIN_API_ACCESS_TOKEN')
API_VERSION = '2024-04'

# String para identificar a imagem placeholder padrão do Shopify
# A URL da imagem padrão do Shopify geralmente contém "no-image-"
PLACEHOLDER_STRING = "no-image-"

def setup_shopify_session():
    """
    Configura e ativa a sessão da API do Shopify com debug de conexão.
    """
    print(f"Tentando conectar à loja: {SHOPIFY_STORE_URL}...")
    try:
        shop_url = f"{SHOPIFY_STORE_URL.replace('https://', '')}/admin"
        shopify.ShopifyResource.set_site(f"https://{shop_url}")
        shopify.ShopifyResource.set_headers({'X-Shopify-Access-Token': ADMIN_API_ACCESS_TOKEN})
        shopify.ShopifyResource.set_version(API_VERSION)
        
        # Teste de conexão: Tenta buscar as informações da loja
        shopify.Shop.current()
        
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
             print("\nCausa provável: 'SHOPIFY_STORE_URL' não encontrada ou digitada incorretamente.")
        else:
            print("\nCausa provável: Erro de rede ou URL/Token formatados incorretamente.")
        print("Script abortado.\n")
        return False
    return True

def get_all_products():
    """
    Busca todos os produtos da loja, lidando com a paginação.
    """
    print("Buscando todos os produtos da loja (isso pode demorar)...")
    products = []
    try:
        # 'fields=' faz a API retornar SÓ os campos que queremos,
        # deixando a busca muito mais rápida.
        page = shopify.Product.find(limit=250, fields="id,title,images")
        products.extend(page)
        
        while page.has_next_page():
            print(f"Buscando mais produtos... (Já carregados: {len(products)})")
            page = page.next_page()
            products.extend(page)
            
        print(f"Total de {len(products)} produtos carregados da loja.")
        print("-" * 40)
        return products
        
    except shopify_exceptions.ResourceNotFound:
        print("Erro: A loja foi encontrada, mas o recurso 'Product' não.")
        return []
    except Exception as e:
        print(f"Erro inesperado ao buscar produtos: {e}")
        return []

def main():
    """
    Função principal para analisar e relatar produtos sem imagem.
    """
    if not setup_shopify_session():
        return # Aborta se a conexão falhar

    all_products = get_all_products()
    if not all_products:
        print("Nenhum produto encontrado ou erro na busca. Saindo.")
        return

    products_no_images = []
    products_with_placeholder = []

    print("Analisando imagens dos produtos...")

    for product in all_products:
        # 1. Verifica se o produto NÃO TEM nenhuma imagem
        if not product.images:
            products_no_images.append(product)
            continue # Já sabemos o problema, vamos para o próximo produto

        # 2. Se tem imagem, verifica se a IMAGEM PRINCIPAL (a primeira) é um placeholder
        # Verificamos apenas a primeira imagem, que é a que aparece 
        # nas coleções e é a mais importante.
        if product.images[0].src and PLACEHOLDER_STRING in product.images[0].src:
            products_with_placeholder.append(product)

    print("\n" + "="*50)
    print(" RELATÓRIO DE DIAGNÓSTICO DE IMAGENS")
    print("="*50)

    # Relatório 1: Produtos com 0 imagens
    if products_no_images:
        print(f"\n🚨 {len(products_no_images)} PRODUTOS NÃO POSSUEM NENHUMA IMAGEM:")
        print("-" * 60)
        for prod in products_no_images:
            # Formata o ID para alinhamento
            print(f"  - [ID: {prod.id:<15}] {prod.title}")
    else:
        print("\n✅ Nenhum produto encontrado com '0' imagens.")

    # Relatório 2: Produtos com placeholder
    if products_with_placeholder:
        print(f"\n⚠️ {len(products_with_placeholder)} PRODUTOS COM IMAGEM 'PLACEHOLDER' (padrão):")
        print("-" * 60)
        for prod in products_with_placeholder:
            print(f"  - [ID: {prod.id:<15}] {prod.title}")
    else:
        print("\n✅ Nenhum produto encontrado com a imagem principal de placeholder.")
        
    print("\n--- Script Finalizado ---")

if __name__ == "__main__":
    main()