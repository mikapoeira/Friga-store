import os
import re
import shopify
import base64
import time
import itertools
from collections import defaultdict
from thefuzz import fuzz

SHOPIFY_STORE_URL = '[CENSORED_SHOPIFY_STORE_URL]'
ADMIN_API_ACCESS_TOKEN = '[CENSORED_ADMIN_API_ACCESS_TOKEN]'
API_VERSION = '2024-04'  # Use uma versão recente da API

# --- MODO DRY-RUN ---
DRY_RUN = True

# --- CONFIGURAÇÃO FUZZY ---
# Nota de corte (em %) para combinações automáticas.
MATCH_THRESHOLD = 90  

# Caminho para a pasta de imagens
IMAGE_DIR = r'D:\Programação\Python\Friga\fotos site friga usa'

def setup_shopify_session():
    """
    Configura e ativa a sessão da API do Shopify usando um Admin Access Token.
    """
    try:
        shop_url = f"{SHOPIFY_STORE_URL.replace('https://', '')}/admin"
        shopify.ShopifyResource.set_site(f"https://{shop_url}")
        shopify.ShopifyResource.set_headers({'X-Shopify-Access-Token': ADMIN_API_ACCESS_TOKEN})
        shopify.ShopifyResource.set_version(API_VERSION) 
        shopify.Shop.current()
        print(f"Conectado com sucesso à loja: {SHOPIFY_STORE_URL} (usando Access Token)")
    except Exception as e:
        print(f"Erro ao conectar na Shopify. Verifica o TOKEN ou a URL.")
        print(f"Detalhe do erro: {e}")
        exit()

def get_all_products():
    """
    Busca todos os produtos da loja, lidando com a paginação.
    """
    print("Buscando todos os produtos da loja (isso pode demorar)...")
    products = []
    try:
        page = shopify.Product.find(limit=250)
        products.extend(page)
        while page.has_next_page():
            print(f"Buscando mais produtos... (Já carregados: {len(products)})")
            page = page.next_page()
            products.extend(page)
        print(f"Total de {len(products)} produtos carregados da loja.")
        return products
    except Exception as e:
        print(f"Erro ao buscar produtos: {e}")
        return []

def group_local_images(image_dir):
    """
    Agrupa as imagens locais pelo "nome base" (Título do Produto).
    A chave do dicionário será o nome base em minúsculas para correspondência.
    Limpa sujeira dos nomes.
    """
    if not os.path.isdir(image_dir):
        print(f"Erro: O diretório de imagens '{image_dir}' não existe.")
        return None
        
    image_groups = defaultdict(list)
    # Regex melhorado para pegar os números no final
    regex_pattern = re.compile(r'[ _]?\(?\d+\)?\.(jpg|jpeg|png|gif)$', re.IGNORECASE)
    extensions = ('.png', '.jpg', '.jpeg', '.gif')

    for filename in os.listdir(image_dir):
        if filename.lower().endswith(extensions):
            
            # Tenta remover a parte numérica (ex: " 1.png")
            base_name = regex_pattern.sub('', filename).strip()
            
            # Se o base_name AINDA tiver a extensão, é pq o regex falhou
            # (ex: era uma imagem única, tipo "elba skirt.png")
            # Então, só removemos a extensão.
            if base_name.lower().endswith(extensions):
                 base_name = os.path.splitext(filename)[0].strip()

            # Limpa lixo comum (pontos, hífens, espaços) do início e do fim
            base_name = base_name.strip(' .-_')

            full_path = os.path.join(image_dir, filename)
            # A chave é o nome base em minúsculas
            if base_name: # Evita chaves vazias se o nome for só lixo
                image_groups[base_name.lower()].append(full_path)
            
    print(f"Encontradas {sum(len(v) for v in image_groups.values())} imagens locais, agrupadas em {len(image_groups)} chaves (Títulos).")
    return image_groups

def upload_image(product_id, image_path):
    """
    Faz o upload de uma única imagem (codificada em base64) para um produto.
    Limpa o nome do arquivo antes de enviar.
    """
    original_filename = os.path.basename(image_path)
    try:
        with open(image_path, "rb") as f:
            encoded_image = base64.b64encode(f.read()).decode('utf-8')

        new_image = shopify.Image({'product_id': product_id})
        new_image.attachment = encoded_image
        
        # Quebra o nome do arquivo em "base" e "extensão"
        base_name, extension = os.path.splitext(original_filename)
        
        # Limpa o "base_name" da mesma forma que limpamos a chave de grupo
        clean_base_name = base_name.strip(' .-_')
        
        # Se o nome ficar vazio (ex: " . . .png"), usa um nome genérico
        if not clean_base_name:
            clean_base_name = "product_image"
            
        # Junta o nome limpo com a extensão original
        clean_filename = f"{clean_base_name}{extension}"
        
        new_image.filename = clean_filename

        if new_image.save():
            # Mostra o nome original e o nome que foi enviado
            print(f"    [SUCESSO] Imagem '{original_filename}' (enviada como '{clean_filename}') para o produto ID {product_id}.")
        else:
            # Mostra o nome que falhou para debug
            print(f"    [FALHA] Erro ao salvar imagem '{original_filename}' (tentativa como '{clean_filename}'). Erros: {new_image.errors.full_messages()}")
        
        time.sleep(1) # Pausa para não estourar o limite da API

    except Exception as e:
        print(f"    [FALHA CRÍTICA] Erro ao processar upload da imagem '{original_filename}': {e}")

def main():
    """
    Função principal com lógica de correspondência exata, "fuzzy" e debug melhorado.
    """
    print("--- Iniciando Script de Upload de Imagens Shopify ---")
    if DRY_RUN:
        print("!!!!!!!! ATENÇÃO: RODANDO EM MODO DRY-RUN (SIMULAÇÃO) !!!!!!!!")
        print(f"!!!!!!!! Nível de confiança 'Fuzzy' definido em: {MATCH_THRESHOLD}% !!!!!!!!")
    
    setup_shopify_session()
    
    local_image_groups = group_local_images(IMAGE_DIR)
    if not local_image_groups:
        print(f"Nenhum grupo de imagem encontrado em '{IMAGE_DIR}'. Saindo.")
        return

    all_products = get_all_products()
    if not all_products:
        print("Nenhum produto encontrado na loja. Saindo.")
        return

    products_matched = 0
    products_skipped = 0
    
    unmatched_products = {}
    unmatched_images = local_image_groups.copy()

    for product in all_products:
        if len(product.images) > 0:
            products_skipped += 1
            continue
        
        if product.title:
            normalized_title = product.title.strip().lower()
            unmatched_products[normalized_title] = product

    print(f"\n--- Processando {len(unmatched_products)} produtos que NÃO possuem imagens ---")

    # --- ETAPA 1: CORRESPONDÊNCIA EXATA ---
    print("\n--- Etapa 1: Buscando combinações exatas (100%) ---")
    for img_key in list(unmatched_images.keys()):
        if img_key in unmatched_products:
            products_matched += 1
            product = unmatched_products[img_key]
            image_paths = unmatched_images[img_key]
            
            print(f"\n[COMBINAÇÃO EXATA ENCONTRADA]")
            print(f"  Nome Base: '{img_key}'")
            print(f"  Produto: '{product.title}' (ID: {product.id})")
            print(f"  Imagens: {len(image_paths)}")

            if DRY_RUN:
                for img_path in image_paths:
                    print(f"    - [DRY-RUN] Enviaria: {os.path.basename(img_path)}")
            else:
                print("  [LIVE-RUN] Iniciando upload...")
                for img_path in image_paths:
                    upload_image(product.id, img_path)
            
            del unmatched_images[img_key]
            del unmatched_products[img_key]

    print(f"\n--- Etapa 2: Buscando combinações 'Fuzzy' (Similaridade > {MATCH_THRESHOLD}%) ---")
    
    # --- ETAPA 2: CORRESPONDÊNCIA FUZZY ---
    for img_key in list(unmatched_images.keys()):
        best_match_title = None
        highest_ratio = 0

        for prod_key in unmatched_products.keys():
            ratio = fuzz.ratio(img_key, prod_key)
            
            if ratio > highest_ratio:
                highest_ratio = ratio
                best_match_title = prod_key

        if highest_ratio >= MATCH_THRESHOLD:
            products_matched += 1
            product = unmatched_products[best_match_title]
            image_paths = unmatched_images[img_key]

            print(f"\n[COMBINAÇÃO FUZZY ENCONTRADA] (Confiança: {highest_ratio}%)")
            print(f"  Nome Base (imagem): '{img_key}'")
            print(f"  Produto Encontrado: '{product.title}' (ID: {product.id})")
            print(f"  Imagens: {len(image_paths)}")
            
            if DRY_RUN:
                for img_path in image_paths:
                    print(f"    - [DRY-RUN] Enviaria: {os.path.basename(img_path)}")
            else:
                print("  [LIVE-RUN] Iniciando upload...")
                for img_path in image_paths:
                    upload_image(product.id, img_path)

            del unmatched_images[img_key]
            del unmatched_products[best_match_title]

    # --- Resumo Final ---
    print("\n--- Resumo da Operação ---")
    print(f"Modo: {'DRY-RUN' if DRY_RUN else 'LIVE (REAL)'}")
    print(f"Total de produtos na loja: {len(all_products)}")
    print(f"Produtos pulados (pois já tinham imagens): {products_skipped}")
    print(f"Total de produtos combinados (exatos + fuzzy): {products_matched}")
    
    # --- BLOCO DE DEBUG DETALHADO (NOVO) ---
    unmatched_img_keys = list(unmatched_images.keys())
    unmatched_prod_keys = list(unmatched_products.keys())

    if unmatched_prod_keys and unmatched_img_keys:
        print(f"\n--- Detalhe da Depuração: Análise 'Fuzzy' dos Itens Não Combinados ---")
        print("Mostrando o arquivo mais 'parecido' para cada produto não combinado (mesmo abaixo da nota de corte):")
        
        # Define o tamanho das colunas dinamicamente, se necessário, ou usa um fixo grande
        col_width_prod = 50
        col_width_img = 50
        
        print("\n{:<{w_prod}} | {:<{w_img}} | {}".format(
            "PRODUTO (Sem Imagem)", 
            "ARQUIVO (Palpite Mais Próximo)", 
            "Confiança (%)", 
            w_prod=col_width_prod, 
            w_img=col_width_img
        ))
        print("-" * (col_width_prod + col_width_img + 18)) # 18 = | + | + Confiança (%)

        # Loop para a análise forense
        for prod_key in sorted(unmatched_prod_keys):
            best_img_match = "Nenhum palpite"
            highest_ratio = 0

            for img_key in unmatched_img_keys:
                ratio = fuzz.ratio(prod_key, img_key)
                if ratio > highest_ratio:
                    highest_ratio = ratio
                    best_img_match = img_key
            
            # Garante que o texto não quebre a formatação
            prod_print = (prod_key[:col_width_prod-2] + '..') if len(prod_key) > col_width_prod else prod_key
            img_print = (best_img_match[:col_width_img-2] + '..') if len(best_img_match) > col_width_img else best_img_match
            
            print("{:<{w_prod}} | {:<{w_img}} | {}%".format(
                f"'{prod_print}'", 
                f"'{img_print}'", 
                highest_ratio,
                w_prod=col_width_prod, 
                w_img=col_width_img
            ))

    # Lista de sobras (para o caso de ter mais arquivos que produtos ou vice-versa)
    if unmatched_img_keys or unmatched_prod_keys:
        print(f"\n--- Listas Completas de Sobras ---")
        print(f"Total de arquivos (grupos) não combinados: {len(unmatched_img_keys)}")
        print(f"Total de produtos (sem imagem) não combinados: {len(unmatched_prod_keys)}")
        print("\n{:<50} | {:<50}".format("ARQUIVOS (Grupos) Sobrando", "PRODUTOS (Sem Imagem) Sobrando"))
        print("-" * 103)

        for img_key, prod_key in itertools.zip_longest(sorted(unmatched_img_keys), sorted(unmatched_prod_keys), fillvalue="---"):
            print("{:<50} | {:<50}".format(f"'{img_key}'", f"'{prod_key}'"))
    
    # <--- FIM DO NOVO BLOCO DE DEBUG ---
            
    print("\n--- Script Finalizado ---")

if __name__ == "__main__":
    def main():
        """
        Função principal modificada para rodar a lógica de match 
        e exibir SOMENTE os produtos da Shopify que não encontraram 
        nenhum grupo de imagem correspondente na pasta local.
        """
        print("--- Iniciando Script de Análise de Imagens Faltando ---")
        
        # --- ETAPAS DE COLETA DE DADOS (Silenciosas) ---
        setup_shopify_session()
        
        local_image_groups = group_local_images(IMAGE_DIR)
        if not local_image_groups:
            print(f"Nenhum grupo de imagem encontrado em '{IMAGE_DIR}'. Saindo.")
            return

        all_products = get_all_products()
        if not all_products:
            print("Nenhum produto encontrado na loja. Saindo.")
            return

        unmatched_products = {}
        unmatched_images = local_image_groups.copy()
        products_skipped = 0

        # Filtra produtos que já têm imagens
        for product in all_products:
            if len(product.images) > 0:
                products_skipped += 1
                continue
            if product.title:
                normalized_title = product.title.strip().lower()
                unmatched_products[normalized_title] = product

        print(f"Analisando {len(unmatched_products)} produtos sem imagem contra {len(unmatched_images)} grupos de fotos...")
        print("Procurando combinações exatas e 'fuzzy'...")

        # --- ETAPA 1: CORRESPONDÊNCIA EXATA (Silenciosa) ---
        # Roda a lógica para remover os matches fáceis
        for img_key in list(unmatched_images.keys()):
            if img_key in unmatched_products:
                # Remove os matches exatos das duas listas
                del unmatched_images[img_key]
                del unmatched_products[img_key]

        # --- ETAPA 2: CORRESPONDÊNCIA FUZZY (Silenciosa) ---
        # Roda a lógica para remover os matches parecidos
        for img_key in list(unmatched_images.keys()):
            best_match_title = None
            highest_ratio = 0

            for prod_key in unmatched_products.keys():
                ratio = fuzz.ratio(img_key, prod_key)
                if ratio > highest_ratio:
                    highest_ratio = ratio
                    best_match_title = prod_key

            if highest_ratio >= MATCH_THRESHOLD:
                # Remove os matches fuzzy das duas listas
                del unmatched_images[img_key]
                del unmatched_products[best_match_title]
        
        # --- EXIBIÇÃO FINAL ---
        print("\n" + "="*50)
        print(" ANÁLISE CONCLUÍDA")
        print("="*50)
        
        unmatched_prod_keys = sorted(list(unmatched_products.keys()))
        
        if not unmatched_prod_keys:
            print("\n🎉 Boas notícias! Todos os produtos sem imagem encontraram um grupo de fotos correspondente.")
        else:
            print(f"\n🚨 Atenção: {len(unmatched_prod_keys)} produtos sem imagem NÃO encontraram arquivos na pasta:")
            print("-" * (80))
            
            for prod_key in unmatched_prod_keys:
                # Pega o ID do produto para referência
                product_id = unmatched_products[prod_key].id
                # Pega o título original (com maiúsculas/minúsculas)
                original_title = unmatched_products[prod_key].title 
                print(f"  - [ID: {product_id:<15}] {original_title}")

        # (Bônus) Opcional: Mostrar os arquivos que sobraram
        unmatched_img_keys = sorted(list(unmatched_images.keys()))
        if unmatched_img_keys:
            print(f"\n📂 (Info) {len(unmatched_img_keys)} grupos de arquivos na pasta NÃO encontraram produtos na loja:")
            print("-" * (80))
            for img_key in unmatched_img_keys:
                print(f"  - '{img_key}'")

        print("\n--- Script Finalizado ---")