"""Fetch public catalog product photos and import verified files into ERP MinIO."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import re
import hashlib
import io
import unicodedata
from urllib.parse import urljoin
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup
from PIL import Image

from seed_full_erp import connect

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / 'product-images' / 'cache'
CACHE.mkdir(parents=True, exist_ok=True)
ASSETS=ROOT/'product-images'/'files'
MANIFEST=ROOT/'product-images'/'manifest.json'


def norm(value):
    value=value.lower().replace('đ','d').replace('p/s','ps').replace('la vie','lavie').replace('chinsu','chin su').replace("lay's",'lay s')
    value=''.join(c for c in unicodedata.normalize('NFKD',value) if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+',' ',value).strip()


def score(target,title):
    wanted=set(norm(target).split())
    actual=set(norm(title).split())
    if not wanted:return 0
    return len(wanted & actual)/len(wanted)


ALIASES={
 'Nuoc suoi':'Nước khoáng Lavie', 'Tra xanh':'Trà xanh Không Độ',
 'Ca phe rang xay':'Cà phê rang xay Trung Nguyên','Banh quy bo':'Bánh quy bơ Danisa',
 'Giay A4':'Giấy in A4','Sach ke toan':'Sách kế toán',
 'The dien thoai':'Thẻ cào điện thoại','Ca phe nhan xuat khau':'Cà phê hạt',
 'Nước suối La Vie':'Nước khoáng Lavie','Nước suối Aquafina':'Nước tinh khiết Aquafina',
 'Bàn chải Oral B':'Bàn chải Oral-B','Khoai tây Lay s':'Khoai tây Lay',
}
RETRY_QUERIES={
 'TEST-TEA-001':'Trà xanh 0 độ','TEST-PAPER-A4':'Giấy A4','TEST-COFFEE-EXPORT':'Cà phê hạt rang',
 'DM-SKU-003-1':'Trà xanh 0 độ','DM-SKU-012-1':'Sữa tươi TH','DM-SKU-019-1':'Milo sữa',
 'DM-SKU-026-1':'Bún Safoco','DM-SKU-028-1':'Cháo Gấu Đỏ','DM-SKU-033-1':'Gạo Bắc Hương',
 'DM-SKU-037-1':'Đậu đỏ','DM-SKU-039-1':'Hạt sen','DM-SKU-044-1':'Nước mắm chinsu',
 'DM-SKU-050-1':'Muối iot Bạc Liêu','DM-SKU-079-1':'Túi rác','DM-SKU-082-1':'Hộp cơm lock',
 'DM-SKU-083-1':'Chảo Sunhouse','DM-SKU-086-1':'Chén Minh Long','DM-SKU-087-1':'Rổ Duy Tân',
 'DM-SKU-088-1':'Thớt nhựa','DM-SKU-089-1':'Dao inox Kiwi',
 'LIVE-5':'Nước tăng lực Number1','LIVE-6':'Trà xanh 0 độ','LIVE-9':'Bia Sài Gòn Special',
 'LIVE-15':'Phở Vifon bò','LIVE-26':'Sữa tươi TH','LIVE-33':'Pate Hạ Long','LIVE-35':'Cá viên',
 'LIVE-39':'Strepsils','LIVE-40':'Halls','LIVE-41':'Vitamin C sủi','LIVE-42':'Omega 3',
 'LIVE-44':'Khẩu trang vải','LIVE-45':'Urgo','LIVE-50':'Xếp hình','LIVE-52':'Xe điều khiển',
 'LIVE-53':'Đồ chơi bác sĩ','LIVE-57':'Xe đẩy','LIVE-59':'Tập 96 trang','LIVE-60':'Bút bi TL 027',
 'LIVE-62':'Thước nhựa','LIVE-63':'Kéo inox','LIVE-64':'Kẹp giấy','LIVE-65':'Kẹp nhựa',
 'LIVE-66':'Compa','LIVE-72':'Hộp cơm inox','LIVE-73':'Ấm inox','LIVE-94':'Diệt gián',
 'LIVE-95':'Vinataba','LIVE-96':'Marlboro','LIVE-97':'Bật lửa','LIVE-98':'Pin Panasonic AA',
}
SOURCE_PAGES={
 'DM-SKU-091-1':'https://thienlong.vn/products/but-bi-thien-long-tl-027',
 'LIVE-60':'https://thienlong.vn/products/but-bi-thien-long-tl-027',
 'DM-SKU-092-1':'https://thienlong.vn/products/but-gel-flexoffice-fo-gelb014-muc-do-muc-tieu-tuan-chau-au',
 'DM-SKU-093-1':'https://thegioivanphongpham.com.vn/collections/but-chi-go-staedtler/products/but-chi-staedtler-135',
 'DM-SKU-096-1':'https://doublea.vn/giay-double-a-70g-a4.html',
 'LIVE-61':'https://doublea.vn/giay-double-a-70g-a4.html',
 'LIVE-36':'https://nhathuoclongchau.com.vn/thuoc/paracetamol-500mg-quang-binh-10x10-22856.html',
 'LIVE-38':'https://nhathuoclongchau.com.vn/thuoc/berberin-4546.html',
 'TEST-TEA-001':'https://vanmart.vn/tra-xanh-khong-do-chai-455ml',
 'DM-SKU-003-1':'https://vanmart.vn/tra-xanh-khong-do-chai-455ml',
 'LIVE-6':'https://vanmart.vn/tra-xanh-khong-do-chai-455ml',
 'LIVE-37':'https://bidiphar.com/product/oresol/',
 'LIVE-39':'https://nhathuoclongchau.com.vn/thuoc/strepsils-original-200-vien-2161.html',
 'LIVE-41':'https://nhathuoclongchau.com.vn/thuoc/vitamin-c-1000mg-opc-10v-1514.html',
 'LIVE-42':'https://nhathuoclongchau.com.vn/thuc-pham-chuc-nang/omega-3-fish-oil-1000mg-goodhealth-150v-29361.html',
 'LIVE-47':'https://www.omronhealthcare-ap.com/vn/product/383-mc-246',
 'LIVE-48':'https://www.omronhealthcare-ap.com/vn/product/1692-hem-7140t1',
 'LIVE-53':'https://knguyen.vn/products/bo-do-choi-bac-si-qua-tang-bioamicus',
 'LIVE-44':'https://antoanviet.com/khau-trang-vai-cotton.html',
 'LIVE-5':'https://lym.vn/san-pham/nuoc-tang-luc-number-1-chai-pet-330-ml/',
 'LIVE-33':'https://www.thehillstore.com.vn/products/pate-gan-ha-long-150g-x-48-hop',
 'LIVE-47':'https://thietbiytephuonghoa.vn/nhiet-ke-dien-tu/nhiet-ke-dien-tu-omron-mc-246.html',
 'LIVE-72':'https://khosithanhhang.com/san-pham/hop-com-giu-nhiet-inox-2-tang-ngan/',
 'DM-SKU-026-1':'https://www.safocofood.com/chi-tiet-san-pham/bun-kho-safoco-400g',
 'DM-SKU-100-1':'https://donghobooks.vn/products/but-da-quang-stabilo-boss-70',
 'LIVE-95':'https://cuahangtienloichungngoc.web-store.online/products/1-bao-thuoc-la-vinataba/e731ad',
 'TEST-BOOK-001':'https://nhasachkinhte.vn/c/sach-ke-toan/p/nguyen-ly-ke-toan-tblt11-theo-thong-tu-so-992025tt-btc-f6f470',
 'TEST-PHONECARD-100':'https://www.phucanh.vn/the-dien-thoai-viettel-100000-dong.html',
 'DM-SKU-086-1':'https://minhlong.com/products/bo-chen-dia-su-minh-long-9-san-pham-co-tim',
 'DM-SKU-087-1':'https://ecoda.vn/san-pham/ro-nhua-duy-tan-chiec.html',
 'LIVE-96':'https://commons.wikimedia.org/wiki/File:Marlboro_red_Old_pack.jpg',
 'TEST-COFFEE-EXPORT':'https://thecilcoffee.com/products/ca-phe-nhan-robusta-che-bien-honey',
 'DM-SKU-100-1':'https://www.hoacuhami.vn/products/but-da-quang-stabilo-boss-original-highlighter-pastel-colors',
 'LIVE-64':'https://ecoda.vn/san-pham/ghim-vong-deli-hop-9.html',
 'LIVE-65':'https://vpponline.vn/ghim-kep-mau-deli-e0024-hop',
 'LIVE-94':'https://www.vn.envu.com/psa/news/co-the-mua-ba-diet-gian-o-dau',
 'LIVE-54':'https://snbshop.vn/products/binh-sua-pp-pigeon-240ml',
 'LIVE-84':'https://dienmaytayho.com/lo-vi-song-sharp-r-205vn-s-20-lit',
 'LIVE-99':'https://denledtphcm.com.vn/products/bong-led-bulb-9w-philips',
 'LIVE-58':'https://www.kidsplaza.vn/bot-an-dam-nestle-cerelac-gao-sua-200g-cho-be-6m.html',
 'LIVE-37':'https://nhathuoclongchau.com.vn/thuoc/oresol-245-dhg-20-goi-27857.html',
 'LIVE-97':'https://tal-haddiema.com/products/bic-pocket-lighter',
}
OFFICE_QUERIES={
 'DM-SKU-094-1':'vở Campus', 'DM-SKU-095-1':'sổ Hồng Hà',
 'DM-SKU-098-1':'bìa hồ sơ A4','DM-SKU-099-1':'kéo văn phòng','DM-SKU-100-1':'Stabilo',
 'DM-SKU-093-1':'bút chì Staedtler',
 'LIVE-62':'thước kẻ','LIVE-63':'kéo văn phòng','LIVE-64':'ghim vòng','LIVE-65':'kẹp bướm',
 'LIVE-66':'compa','LIVE-67':'Casio fx-580VN',
}
CATEGORY_PAGES={
 'DM-SKU-033-1':('https://nongsanthaibinh.vn/danh-muc/gao-bac-huong/','Gạo Bắc Hương'),
 'DM-SKU-082-1':('https://www.locknlock.vn/vi-vn/hop-dung-com-trua/','Hộp cơm'),
 'LIVE-40':('https://wowmart.vn/brand/halls/','Halls'),
 'LIVE-57':('https://concung.com/xe-day-101426.html','Xe đẩy'),
 'LIVE-98':('https://pinbaohung.com/pin-aa-panasonic-pin-alkaline','Pin AA Panasonic'),
}


def category_photos(url,query):
    page=BeautifulSoup(fetch(url).text,'html.parser')
    found=[]
    for a in page.find_all('a',href=True):
        im=a.find('img')
        if not im:continue
        title=im.get('alt') or a.get('title') or a.get_text(' ',strip=True)
        src=im.get('data-src') or im.get('data-original') or im.get('src')
        if not src or src.startswith('data:') or not title:continue
        found.append({'title':title,'image_url':urljoin(url,src),'source_url':urljoin(url,a['href']),
                      'source':url.split('/')[2],'match_score':score(query,title)})
    found.sort(key=lambda c:(c['match_score'],-len(c['title'])),reverse=True)
    return found[:8]


def page_photo(url):
    cached=CACHE/('page-'+hashlib.sha256(url.encode()).hexdigest()[:16]+'.html')
    if not cached.exists():cached.write_text(fetch(url).text,encoding='utf-8')
    page=BeautifulSoup(cached.read_text(encoding='utf-8'),'html.parser')
    meta=page.select_one('meta[property="og:image"]')
    title=page.select_one('meta[property="og:title"]') or page.title
    specific=page.select_one('img.custom-img-product')
    if 'omronhealthcare-ap.com/vn/product/' in url:
        specific=page.select_one('img[src*="Content/uploads/products/"][alt*="HEM-"]')
    if specific:
        image=urljoin(url,specific.get('src',''))
    elif meta:
        image=urljoin(url,meta.get('content',''))
    else:
        images=[]
        for im in page.find_all('img'):
            source=im.get('data-src') or im.get('data-original') or im.get('src')
            if source and not source.startswith('data:'):
                images.append((score(title.get('content') or title.get_text(),im.get('alt','')),source))
        images.sort(reverse=True)
        if not images or images[0][0]<0.3:raise ValueError('Page has no product photo')
        image=urljoin(url,images[0][1])
    return {'title':title.get('content') or title.get_text(), 'image_url':image,
            'source_url':url,'source':url.split('/')[2],'match_score':1,'selection':'Reviewed product page'}


def office_search(query):
    url='https://thegioivanphongpham.com.vn/search?type=product&q='+quote_plus(query)
    page=BeautifulSoup(fetch(url).text,'html.parser')
    (CACHE/('office-'+hashlib.sha256(query.encode()).hexdigest()[:12]+'.html')).write_text(str(page),encoding='utf-8')
    found=[]
    for a in page.find_all('a',href=True):
        im=a.find('img')
        if not im or '/products/' not in a['href']:continue
        title=im.get('alt') or a.get('title') or a.get_text(' ',strip=True)
        src=im.get('data-src') or im.get('data-original') or im.get('src')
        if not src or src.startswith('data:'):continue
        found.append({'title':title,'image_url':urljoin(url,src),'source_url':urljoin(url,a['href']),
            'source':'Thế giới văn phòng phẩm','match_score':score(query,title)})
    found.sort(key=lambda c:c['match_score'],reverse=True)
    return found[:8]


def supplement():
    for filename in ['candidates.json','live-candidates.json']:
        path=ROOT/'product-images'/filename
        rows=json.loads(path.read_text(encoding='utf-8'))
        def one(row):
            key=row['sku']
            try:
                if key in SOURCE_PAGES:row['selected']=page_photo(SOURCE_PAGES[key])
                if key in OFFICE_QUERIES:row['candidates']=office_search(OFFICE_QUERIES[key])
                if key in CATEGORY_PAGES:row['candidates']=category_photos(*CATEGORY_PAGES[key])
                if row.get('preferred_source_url'):row['selected']=page_photo(row['preferred_source_url'])
                if key=='DM-SKU-093-1' and row['candidates']:
                    row['selected']=row['candidates'][0]|{'selection':'Reviewed product photo','match_score':1}
                if row.get('selected'):row.pop('blocked',None)
            except Exception as error:row['supplement_error']=type(error).__name__
            return row
        rows=list(ThreadPoolExecutor(4).map(one,rows))
        path.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(filename,json.dumps({'selected':sum(bool(r.get('selected')) for r in rows),'missing':[r['sku'] for r in rows if not r.get('selected') and not r['candidates']]},ensure_ascii=True),flush=True)


def retry_matches():
    for filename in ['candidates.json','live-candidates.json']:
        path=ROOT/'product-images'/filename
        rows=json.loads(path.read_text(encoding='utf-8'))
        def one(row):
            query=RETRY_QUERIES.get(row['sku'])
            if not query:return row
            try:
                candidates=coop_search(query)
                for c in candidates:c['match_score']=score(query,c['title'])
                candidates.sort(key=lambda c:(c['match_score'],-len(c['title'])),reverse=True)
                return {**row,'search_query':query,'candidates':candidates[:8]}
            except Exception:return row
        rows=list(ThreadPoolExecutor(4).map(one,rows))
        path.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(filename, json.dumps({r['sku']:[c['title'] for c in r['candidates'][:3]] for r in rows if r['sku'] in RETRY_QUERIES},ensure_ascii=True),flush=True)


def products():
    connection=connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT p.id,p.name,min(v.sku) FROM products p LEFT JOIN product_variants v ON v.product_id=p.id WHERE NOT p.is_deleted GROUP BY p.id ORDER BY p.id')
            return [dict(zip(['product_id','name','sku'],row)) for row in cursor.fetchall()]
    finally:
        connection.close()


def coop_search(query):
    path=CACHE/('search-'+hashlib.sha256(query.encode()).hexdigest()[:20]+'.json')
    if path.exists():return json.loads(path.read_text(encoding='utf-8'))
    response=requests.post('https://discovery.tekoapis.com/api/v1/search',json={
        'terminalCode':'134_sgc','terminalId':26607,'query':query,
        'pagination':{'page':1,'limit':12},'filter':{},'sorting':{},'returnFilterable':[],'fieldMask':[]},timeout=(10,30))
    response.raise_for_status()
    body=response.json()
    if body.get('code')!='0':raise RuntimeError('Public catalog search failed')
    result=[{'title':p['productInfo']['name'],'image_url':p['productInfo'].get('imageUrl'),
             'source_url':'https://cooponline.vn/'+p['productInfo']['canonical'],'source':'Co.op Online'}
            for p in body.get('result',{}).get('products',[]) if p.get('productInfo',{}).get('imageUrl')]
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return result


def win_candidates(query):
    sitemap=CACHE/'win-sitemap.xml'
    if not sitemap.exists():return []
    soup=BeautifulSoup(sitemap.read_text(encoding='utf-8'),'xml')
    urls=[tag.get_text() for tag in soup.find_all('loc') if '/products/' in tag.get_text()]
    urls.sort(key=lambda u:score(query,u.split('/products/')[-1]),reverse=True)
    found=[]
    for url in urls[:2]:
        if score(query,url.split('/products/')[-1])<0.6:continue
        response=fetch(url)
        page=BeautifulSoup(response.text,'html.parser')
        image=page.select_one('meta[property="og:image"]')
        title=page.select_one('meta[property="og:title"]')
        if image and title:
            found.append({'title':title['content'],'image_url':image['content'],'source_url':url,'source':'WinMart'})
    return found


def collect_one(product):
    target=ALIASES.get(product['name'],product['name'])
    candidates=coop_search(target)
    for c in candidates:c['match_score']=score(target,c['title'])
    candidates.sort(key=lambda c:(c['match_score'],-len(c['title'])),reverse=True)
    if not candidates or candidates[0]['match_score']<0.65:
        candidates+=win_candidates(target)
        for c in candidates:c['match_score']=score(target,c['title'])
        candidates.sort(key=lambda c:(c['match_score'],-len(c['title'])),reverse=True)
    return {**product,'search_query':target,'candidates':candidates[:5]}


def collect():
    all_products=products()
    results=[]
    def safe(product):
        try:return collect_one(product)
        except Exception as error:return {**product,'error':type(error).__name__,'candidates':[]}
    with ThreadPoolExecutor(4) as pool:
        for i,row in enumerate(pool.map(safe,all_products),1):
            results.append(row)
            if i%20==0:print(json.dumps({'searched':i,'total':len(all_products)}),flush=True)
    (ROOT/'product-images'/'candidates.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'searched':len(results),'missing':[p['name'] for p in results if not p['candidates'] or p['candidates'][0]['match_score']<0.65]},ensure_ascii=True))






def live_session():
    session=requests.Session()
    response=session.post('http://localhost:8080/api/auth/login',json={'username':'nhankien','password':'123456'},timeout=10)
    response.raise_for_status()
    session.headers['Authorization']='Bearer '+response.json()['data']['accessToken']
    return session


def collect_live():
    session=live_session()
    response=session.get('http://localhost:8080/api/products',params={'size':100},timeout=20)
    response.raise_for_status()
    items=response.json()['data']['content']
    def one(product):
        row={'product_id':product['productId'],'live_product_id':product['productId'],'name':product['name'],'sku':'LIVE-'+str(product['productId'])}
        try:return collect_one(row)
        except Exception as error:return {**row,'error':type(error).__name__,'candidates':[]}
    results=[]
    with ThreadPoolExecutor(4) as pool:
        for i,row in enumerate(pool.map(one,items),1):
            results.append(row)
            if i%20==0:print(json.dumps({'live_searched':i}),flush=True)
    (ROOT/'product-images'/'live-candidates.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'live_searched':len(results),'missing':[p['name'] for p in results if not p['candidates'] or p['candidates'][0]['match_score']<0.65]},ensure_ascii=True))


def download(live=False):
    ASSETS.mkdir(exist_ok=True)
    filename='live-candidates.json' if live else 'candidates.json'
    rows=json.loads((ROOT/'product-images'/filename).read_text(encoding='utf-8'))
    def one(row):
        candidate=row.get('selected') or (row['candidates'][0] if row['candidates'] else None)
        if not candidate or candidate.get('match_score',1)<0.65:return {**row,'error':'No confirmed image match'}
        if row.get('blocked'):return {**row,'error':'Needs exact product match'}
        cached=CACHE/('image-'+hashlib.sha256(candidate['image_url'].encode()).hexdigest()+'.bin')
        if cached.exists():content=cached.read_bytes()
        else:
            content=fetch(candidate['image_url']).content
            cached.write_bytes(content)
        if len(content)>5*1024*1024:raise ValueError('Image exceeds 5MB')
        with Image.open(io.BytesIO(content)) as im:
            width,height=im.size;fmt=im.format
            im.verify()
        ext={'JPEG':'jpg','PNG':'png','WEBP':'webp'}.get(fmt)
        if not ext or min(width,height)<120:raise ValueError('Invalid catalog image format/size')
        digest=hashlib.sha256(content).hexdigest()
        path=ASSETS/(row['sku'].lower()+'-'+digest[:12]+'.'+ext)
        path.write_bytes(content)
        return {k:row[k] for k in ['product_id','name','sku','live_product_id'] if k in row}|candidate|{
            'file':str(path.relative_to(ROOT/'product-images')).replace('\\','/'),
            'sha256':digest,'bytes':len(content),'width':width,'height':height,
            'content_type':{'jpg':'image/jpeg','png':'image/png','webp':'image/webp'}[ext]}
    def safe(row):
        try:return one(row)
        except Exception as error:return {**row,'error':type(error).__name__}
    results=list(ThreadPoolExecutor(4).map(safe,rows))
    manifest=ROOT/'product-images'/'manifest-live.json' if live else MANIFEST
    manifest.write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'manifest':manifest.name,'downloaded':sum('file' in p for p in results),'missing':[(p['sku'],p['name'],p.get('error')) for p in results if 'file' not in p]},ensure_ascii=True),flush=True)


def import_images():
    from import_product_images import import_images as run
    run()


def import_live():
    session=live_session()
    response=session.get('http://localhost:8080/api/products',params={'size':100},timeout=20)
    response.raise_for_status()
    before=response.json()['data']['content']
    (CACHE/'api-before-images.json').write_text(json.dumps(before,ensure_ascii=False,indent=2),encoding='utf-8')
    current={p['productId']:p for p in before}
    rows=json.loads((ROOT/'product-images'/'manifest-live.json').read_text(encoding='utf-8'))
    uploaded=0
    for row in rows:
        if not row.get('file'):continue
        product_id=row['live_product_id']
        if current[product_id]['name']!=row['name']:raise RuntimeError('Live product name changed')
        path=ROOT/'product-images'/row['file']
        payload={}
        if current[product_id].get('imageUrl'):
            detail=session.get(f'http://localhost:8080/api/products/{product_id}',timeout=15)
            detail.raise_for_status()
            images=detail.json()['data']['images']
            if any(p['fileName']==path.name for p in images):continue
            own=[p['id'] for p in images if p['fileName'].startswith(row['sku'].lower()+'-')]
            if not own:continue
            payload={'deleteImageIds':own}
        with path.open('rb') as image:
            response=session.put(f'http://localhost:8080/api/products/{product_id}',
                files={'data':(None,json.dumps(payload),'application/json'),'images':(path.name,image,row['content_type'])},timeout=30)
        response.raise_for_status()
        uploaded+=1
        if uploaded%20==0:print(json.dumps({'live_uploaded':uploaded}),flush=True)
    response=session.get('http://localhost:8080/api/products',params={'size':100},timeout=20)
    response.raise_for_status()
    after=response.json()['data']['content']
    for p in after:
        prior=current[p['productId']]
        if {k:v for k,v in p.items() if k!='imageUrl'}!={k:v for k,v in prior.items() if k!='imageUrl'}:
            raise RuntimeError('Unexpected business field change during photo import')
    def verify_image(product):
        url=product.get('imageUrl')
        if not url:return product['productId'],False
        r=requests.get(url,timeout=15)
        if r.status_code!=200:return product['productId'],False
        try:
            with Image.open(io.BytesIO(r.content)) as im:im.verify()
            return product['productId'],True
        except Exception:return product['productId'],False
    verified=list(ThreadPoolExecutor(4).map(verify_image,after))
    result={'total_products':len(after),'new_photos':uploaded,'valid_images':sum(ok for _,ok in verified),
            'missing_or_broken':[pid for pid,ok in verified if not ok],'business_fields_preserved':True}
    (ROOT/'product-images'/'live-import-report.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result),flush=True)


def fetch(url):
    response = requests.get(url, timeout=(10, 35), headers={'User-Agent': 'SmallBizDemoCatalog/1.0'})
    response.raise_for_status()
    return response




if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect',action='store_true')
    parser.add_argument('--download',action='store_true')
    parser.add_argument('--import-images',action='store_true')
    parser.add_argument('--collect-live',action='store_true')
    parser.add_argument('--retry',action='store_true')
    parser.add_argument('--supplement',action='store_true')
    parser.add_argument('--download-live',action='store_true')
    parser.add_argument('--import-live',action='store_true')
    args=parser.parse_args()
    if args.collect:collect()
    if args.collect_live:collect_live()
    if args.retry:retry_matches()
    if args.supplement:supplement()
    if args.download:download()
    if args.download_live:download(live=True)
    if args.import_images:import_images()
    if args.import_live:import_live()
