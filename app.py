import sqlite3
import os
from datetime import datetime, date, timedelta
from io import BytesIO
from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash, send_file
import pdfkit
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'tajny_klucz_sesji_coffee_seller'
app.permanent_session_lifetime = timedelta(days=7)

@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

DB_NAME = 'coffee_baza.db'

def get_db_path():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, DB_NAME)

def get_db_connection():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn

def inicjalizuj_baze():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Pracownik (
            id_pracownika INTEGER PRIMARY KEY AUTOINCREMENT,
            imie VARCHAR(50),
            nazwisko VARCHAR(50),
            stanowisko VARCHAR(50),
            email VARCHAR(100),
            telefon VARCHAR(20),
            data_zatrudnienia DATE,
            efektywnosc_ocena INTEGER DEFAULT 5,
            login VARCHAR(50) UNIQUE,
            haslo VARCHAR(200)
        )
    """)
    try: cursor.execute("ALTER TABLE Pracownik ADD COLUMN login VARCHAR(50)")
    except: pass
    try: cursor.execute("ALTER TABLE Pracownik ADD COLUMN haslo VARCHAR(200)")
    except: pass

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Produkt (
            id_produktu INTEGER PRIMARY KEY AUTOINCREMENT,
            nazwa VARCHAR(100) NOT NULL,
            kategoria VARCHAR(50),
            cena_netto REAL,
            stawka_VAT INTEGER,
            cena_brutto REAL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Magazyn (
            id_magazynu INTEGER PRIMARY KEY AUTOINCREMENT,
            id_produktu INTEGER,
            ilosc INTEGER,
            data_waznosci DATE,
            FOREIGN KEY(id_produktu) REFERENCES Produkt(id_produktu)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Zamowienie (
            id_zamowienia INTEGER PRIMARY KEY AUTOINCREMENT,
            data_zamowienia DATE,
            godzina VARCHAR(10),
            id_kasjera INTEGER,
            metoda_platnosci VARCHAR(50),
            status VARCHAR(20) DEFAULT 'Opłacone',
            FOREIGN KEY(id_kasjera) REFERENCES Pracownik(id_pracownika)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Zamowienie_produktu (
            id_zamowienia INTEGER,
            id_produktu INTEGER,
            ilosc INTEGER,
            FOREIGN KEY(id_zamowienia) REFERENCES Zamowienie(id_zamowienia),
            FOREIGN KEY(id_produktu) REFERENCES Produkt(id_produktu)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Faktura (
            id_faktury INTEGER PRIMARY KEY AUTOINCREMENT,
            id_zamowienia INTEGER,
            data_wystawienia DATE,
            kwota_netto REAL,
            kwota_brutto REAL,
            typ VARCHAR(20),
            id_kasjera INTEGER,
            nip VARCHAR(20),
            nazwa_klienta VARCHAR(200),
            adres VARCHAR(200),
            FOREIGN KEY(id_zamowienia) REFERENCES Zamowienie(id_zamowienia)
        )
    """)
    try: cursor.execute("ALTER TABLE Faktura ADD COLUMN nip VARCHAR(20)")
    except: pass
    try: cursor.execute("ALTER TABLE Faktura ADD COLUMN nazwa_klienta VARCHAR(200)")
    except: pass
    try: cursor.execute("ALTER TABLE Faktura ADD COLUMN adres VARCHAR(200)")
    except: pass

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Reklamacja (
            id_reklamacji INTEGER PRIMARY KEY AUTOINCREMENT,
            id_faktury INTEGER,
            data_zgloszenia DATE,
            powod TEXT,
            opis_szczegolowy TEXT,
            status VARCHAR(20),
            decyzja_admina TEXT,
            FOREIGN KEY(id_faktury) REFERENCES Faktura(id_faktury)
        )
    """)

    users_to_add = [
        ('Wlasciciel', 'wlasciciel', 'Jan', 'Szef', 'Właściciel'),
        ('Kasjer', 'kasjer', 'Anna', 'Sprzedawczyk', 'Kasjer'),
        ('pracownik_kuchni', 'kuchnia', 'Piotr', 'Kucharz', 'Kucharz')
    ]

    for login, raw_pass, imie, nazwisko, stanowisko in users_to_add:
        exist = cursor.execute("SELECT id_pracownika FROM Pracownik WHERE login = ?", (login,)).fetchone()
        if not exist:
            hashed_pass = generate_password_hash(raw_pass)
            cursor.execute("""
                INSERT INTO Pracownik (imie, nazwisko, stanowisko, email, telefon, data_zatrudnienia, login, haslo) 
                VALUES (?, ?, ?, 'system@coffee.pl', '000-000-000', ?, ?, ?)
            """, (imie, nazwisko, stanowisko, date.today(), login, hashed_pass))
            print(f"Dodano użytkownika: {login}")

    conn.commit()
    conn.close()

with app.app_context():
    inicjalizuj_baze()

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM Pracownik WHERE login = ?", (username,)).fetchone()
        conn.close()

        if user:
            if check_password_hash(user['haslo'], password):
                session.permanent = True
                session['user_id'] = user['id_pracownika']
                session['user_name'] = f"{user['imie']} {user['nazwisko']}"
                stanowisko = user['stanowisko'].lower()
                
                if 'właściciel' in stanowisko or 'admin' in stanowisko:
                    session['role'] = 'admin'
                    return redirect(url_for('dashboard_admin'))
                elif 'kasjer' in stanowisko:
                    session['role'] = 'kasjer'
                    return redirect(url_for('dashboard_kasjer'))
                elif 'kucharz' in stanowisko or 'kuchnia' in stanowisko or 'pomoc' in stanowisko:
                    session['role'] = 'pracownik'
                    return redirect(url_for('dashboard_pracownik'))
                else:
                    return render_template('login.html', error="Brak przypisanej roli.")
            else:
                return render_template('login.html', error="Błędne hasło!")
        else:
            return render_template('login.html', error="Użytkownik nie istnieje.")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard/kasjer')
def dashboard_kasjer():
    return render_template('dashboard_kasjer.html') if session.get('role') else redirect(url_for('login'))

@app.route('/dashboard/pracownik')
def dashboard_pracownik():
    return render_template('dashboard_pracownik.html') if session.get('role') else redirect(url_for('login'))

@app.route('/dashboard/admin')
def dashboard_admin():
    return render_template('dashboard_admin.html') if session.get('role') else redirect(url_for('login'))

@app.route('/pos')
def pos():
    if session.get('role') is None: return redirect(url_for('login'))
    conn = get_db_connection()
    query = """
        SELECT p.id_produktu, p.nazwa, p.kategoria, p.cena_brutto, COALESCE(SUM(m.ilosc), 0) as ilosc_w_magazynie
        FROM Produkt p LEFT JOIN Magazyn m ON p.id_produktu = m.id_produktu
        GROUP BY p.id_produktu, p.nazwa, p.kategoria, p.cena_brutto ORDER BY p.nazwa
    """
    produkty = conn.execute(query).fetchall()
    conn.close()
    return render_template('pos.html', produkty=produkty)

@app.route('/magazyn')
def magazyn():
    if session.get('role') is None: return redirect(url_for('login'))
    conn = get_db_connection()
    stany = conn.execute("""
        SELECT m.id_magazynu, p.id_produktu, p.nazwa, m.ilosc, m.data_waznosci
        FROM Magazyn m JOIN Produkt p ON m.id_produktu = p.id_produktu 
        ORDER BY p.nazwa ASC, m.data_waznosci ASC
    """).fetchall()
    conn.close()
    role = session.get('role')
    powrot = url_for(f'dashboard_{role}' if role != 'admin' else 'dashboard_admin')
    return render_template('magazyn.html', stany=stany, powrot_url=powrot)

@app.route('/edytuj_pozycje/<int:id_magazynu>', methods=['GET', 'POST'])
def edytuj_pozycje(id_magazynu):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    conn = get_db_connection()
    if request.method == 'POST':
        try:
            id_p = request.form['id_produktu_hidden']
            brutto = float(request.form['cena_brutto'])
            vat = float(request.form['stawka_vat'])
            netto = round(brutto / (1 + vat/100), 2)
            conn.execute("UPDATE Produkt SET nazwa=?, kategoria=?, cena_brutto=?, cena_netto=?, stawka_VAT=? WHERE id_produktu=?", 
                         (request.form['nazwa'], request.form['kategoria'], brutto, netto, vat, id_p))
            conn.execute("UPDATE Magazyn SET ilosc=?, data_waznosci=? WHERE id_magazynu=?", 
                         (request.form['ilosc'], request.form['data_waznosci'], id_magazynu))
            conn.commit()
            flash('Zaktualizowano.', 'success')
            return redirect(url_for('magazyn'))
        except Exception as e:
            flash(f'Błąd: {str(e)}', 'error')
        finally:
            conn.close()
    p = conn.execute("SELECT m.id_magazynu, p.*, m.ilosc, m.data_waznosci FROM Magazyn m JOIN Produkt p ON m.id_produktu = p.id_produktu WHERE m.id_magazynu = ?", (id_magazynu,)).fetchone()
    conn.close()
    return render_template('edytuj_produkt.html', p=p) if p else redirect(url_for('magazyn'))

@app.route('/usun_pozycje/<int:id_magazynu>', methods=['POST'])
def usun_pozycje(id_magazynu):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    conn = get_db_connection()
    conn.execute("DELETE FROM Magazyn WHERE id_magazynu = ?", (id_magazynu,))
    conn.commit()
    conn.close()
    flash('Usunięto.', 'success')
    return redirect(url_for('magazyn'))

@app.route('/faktury')
def faktury():
    if session.get('role') is None: return redirect(url_for('login'))
    conn = get_db_connection()
    faktury_list = conn.execute("SELECT * FROM Faktura ORDER BY id_faktury DESC").fetchall()
    conn.close()
    role = session.get('role')
    powrot = url_for(f'dashboard_{role}' if role != 'admin' else 'dashboard_admin')
    return render_template('faktury.html', faktury=faktury_list, powrot_url=powrot)

@app.route('/pracownicy')
def pracownicy():
    if session.get('role') != 'admin': return redirect(url_for('login'))
    conn = get_db_connection()
    lista = conn.execute("SELECT * FROM Pracownik ORDER BY nazwisko ASC").fetchall()
    conn.close()
    return render_template('pracownicy.html', pracownicy=lista)

@app.route('/dodaj_produkt', methods=['GET', 'POST'])
def dodaj_produkt():
    if session.get('role') != 'admin': return redirect(url_for('login'))
    if request.method == 'POST':
        conn = get_db_connection()
        try:
            brutto = float(request.form['cena_brutto'])
            vat = float(request.form['stawka_vat'])
            netto = round(brutto / (1 + vat/100), 2)
            cur = conn.cursor()
            cur.execute("INSERT INTO Produkt (nazwa, kategoria, cena_netto, stawka_VAT, cena_brutto) VALUES (?,?,?,?,?)",
                        (request.form['nazwa'], request.form['kategoria'], netto, vat, brutto))
            nid = cur.lastrowid
            cur.execute("INSERT INTO Magazyn (id_produktu, ilosc, data_waznosci) VALUES (?,?,?)",
                        (nid, request.form['ilosc'], request.form['data_waznosci']))
            conn.commit()
            return redirect(url_for('magazyn'))
        except Exception as e:
            flash(str(e), 'error')
        finally:
            conn.close()
    return render_template('dodaj_produkt.html')

@app.route('/dodaj_pracownika', methods=['GET', 'POST'])
def dodaj_pracownika():
    if session.get('role') != 'admin': return redirect(url_for('login'))
    if request.method == 'POST':
        try:
            imie, nazwisko = request.form['imie'], request.form['nazwisko']
            login_gen = f"{imie}.{nazwisko}".lower()
            haslo_gen = generate_password_hash("12345")
            conn = get_db_connection()
            conn.execute("INSERT INTO Pracownik (imie, nazwisko, stanowisko, email, telefon, data_zatrudnienia, efektywnosc_ocena, login, haslo) VALUES (?,?,?,?,?,?,5,?,?)",
                         (imie, nazwisko, request.form['stanowisko'], request.form['email'], request.form['telefon'], request.form['data_zatrudnienia'], login_gen, haslo_gen))
            conn.commit()
            conn.close()
            flash(f'Dodano. Login: {login_gen}, Hasło: 12345', 'success')
            return redirect(url_for('pracownicy'))
        except Exception as e:
            flash(str(e), 'error')
    return render_template('dodaj_pracownika.html')

@app.route('/edytuj_pracownika/<int:id_pracownika>', methods=['GET', 'POST'])
def edytuj_pracownika(id_pracownika):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    conn = get_db_connection()
    if request.method == 'POST':
        conn.execute("UPDATE Pracownik SET imie=?, nazwisko=?, stanowisko=?, email=?, telefon=?, data_zatrudnienia=? WHERE id_pracownika=?",
                     (request.form['imie'], request.form['nazwisko'], request.form['stanowisko'], request.form['email'], request.form['telefon'], request.form['data_zatrudnienia'], id_pracownika))
        conn.commit()
        conn.close()
        flash('Zaktualizowano.', 'success')
        return redirect(url_for('pracownicy'))
    p = conn.execute("SELECT * FROM Pracownik WHERE id_pracownika = ?", (id_pracownika,)).fetchone()
    conn.close()
    return render_template('edytuj_pracownika.html', p=p)

@app.route('/usun_pracownika/<int:id_pracownika>', methods=['POST'])
def usun_pracownika(id_pracownika):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    conn = get_db_connection()
    conn.execute("DELETE FROM Pracownik WHERE id_pracownika = ?", (id_pracownika,))
    conn.commit()
    conn.close()
    return redirect(url_for('pracownicy'))


@app.route('/zamowienia_kuchnia')
def zamowienia_kuchnia():
    if session.get('role') is None: return redirect(url_for('login'))
    conn = get_db_connection()
    raw = conn.execute("""
        SELECT z.id_zamowienia, z.godzina, p.nazwa, zp.ilosc FROM Zamowienie z
        JOIN Zamowienie_produktu zp ON z.id_zamowienia = zp.id_zamowienia
        JOIN Produkt p ON zp.id_produktu = p.id_produktu
        WHERE z.data_zamowienia = date('now') AND z.status = 'Opłacone' 
        ORDER BY z.id_zamowienia DESC
    """).fetchall()
    conn.close()
    zamowienia = {}
    for r in raw:
        if r['id_zamowienia'] not in zamowienia:
            zamowienia[r['id_zamowienia']] = {'id': r['id_zamowienia'], 'godzina': r['godzina'], 'produkty': []}
        zamowienia[r['id_zamowienia']]['produkty'].append({'nazwa': r['nazwa'], 'ilosc': r['ilosc']})
    return render_template('zamowienia_kuchnia.html', zamowienia=zamowienia)

@app.route('/aktualizuj_magazyn', methods=['GET', 'POST'])
def aktualizuj_magazyn():
    if session.get('role') not in ['pracownik', 'admin']: return redirect(url_for('login'))
    conn = get_db_connection()
    if request.method == 'POST':
        for k, v in request.form.items():
            if k.startswith('ilosc_'):
                conn.execute("UPDATE Magazyn SET ilosc = ? WHERE id_magazynu = ?", (int(v), k.split('_')[1]))
        conn.commit()
        return redirect(url_for('aktualizuj_magazyn'))
    stany = conn.execute("SELECT m.id_magazynu, p.nazwa, m.ilosc, m.data_waznosci FROM Magazyn m JOIN Produkt p ON m.id_produktu = p.id_produktu ORDER BY p.nazwa ASC").fetchall()
    conn.close()
    return render_template('aktualizuj_magazyn.html', stany=stany)


@app.route('/zrealizuj_zamowienie/<int:id_zamowienia>', methods=['POST'])
def zrealizuj_zamowienie(id_zamowienia):
    if session.get('role') not in ['pracownik', 'admin']: return redirect(url_for('login'))
    conn = get_db_connection()
    
    conn.execute("UPDATE Zamowienie SET status = 'Wydano' WHERE id_zamowienia = ?", (id_zamowienia,))
    
    conn.commit()
    conn.close()
    return redirect(url_for('zamowienia_kuchnia'))

@app.route('/api/zloz_zamowienie', methods=['POST'])
def zloz_zamowienie():
    data = request.get_json()
    items = data.get('items')
    if not items: return jsonify({'success': False, 'message': 'Pusty koszyk'})
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cur_date = date.today().strftime('%Y-%m-%d')
        cur_time = datetime.now().strftime('%H:%M:%S')
        id_kasjera = session.get('user_id', 1) 

        cursor.execute("INSERT INTO Zamowienie (data_zamowienia, godzina, id_kasjera, metoda_platnosci, status) VALUES (?,?,?,?,?)",
                       (cur_date, cur_time, id_kasjera, data.get('payment_method'), 'Opłacone'))
        zam_id = cursor.lastrowid
        
        suma = 0.0
        for item in items:
            suma += (item['price'] * item['quantity'])
            cursor.execute("INSERT INTO Zamowienie_produktu (id_zamowienia, id_produktu, ilosc) VALUES (?,?,?)", 
                           (zam_id, item['id'], item['quantity']))
            cursor.execute("UPDATE Magazyn SET ilosc = ilosc - ? WHERE id_produktu = ?", 
                           (item['quantity'], item['id']))
        
        dane = data.get('invoice_data', {})
        typ = 'Faktura VAT' if data.get('doc_type') == 'faktura' else 'Paragon'
        nip = dane.get('nip') if typ == 'Faktura VAT' else None
        klient = dane.get('nazwa') if typ == 'Faktura VAT' else None
        adres = dane.get('adres') if typ == 'Faktura VAT' else None
        
        cursor.execute("""
            INSERT INTO Faktura (id_zamowienia, data_wystawienia, kwota_netto, kwota_brutto, typ, id_kasjera, nip, nazwa_klienta, adres)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (zam_id, cur_date, round(suma/1.23, 2), suma, typ, id_kasjera, nip, klient, adres))
        
        faktura_id = cursor.lastrowid 
        conn.commit()
        return jsonify({'success': True, 'order_id': zam_id, 'invoice_id': faktura_id})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'message': f"Błąd bazy: {str(e)}"})
    finally:
        conn.close()

@app.route('/pobierz_dokument/<int:id_faktury>')
def pobierz_dokument(id_faktury):
    if session.get('role') is None: return redirect(url_for('login'))
    conn = get_db_connection()
    faktura = conn.execute("""
        SELECT f.*, z.data_zamowienia, z.godzina, z.metoda_platnosci, p.imie || ' ' || p.nazwisko as kasjer
        FROM Faktura f 
        JOIN Zamowienie z ON f.id_zamowienia = z.id_zamowienia
        JOIN Pracownik p ON z.id_kasjera = p.id_pracownika
        WHERE f.id_faktury = ?
    """, (id_faktury,)).fetchone()
    
    if not faktura: return "Brak dokumentu", 404
    items_db = conn.execute("SELECT p.nazwa, zp.ilosc, p.cena_brutto, p.stawka_VAT FROM Zamowienie_produktu zp JOIN Produkt p ON zp.id_produktu = p.id_produktu WHERE zp.id_zamowienia = ?", (faktura['id_zamowienia'],)).fetchall()
    conn.close()

    items = []
    total_netto = 0
    total_vat = 0
    for i in items_db:
        brutto = i['cena_brutto'] * i['ilosc']
        netto = round(brutto / (1 + i['stawka_VAT']/100), 2)
        items.append({
            'nazwa': i['nazwa'], 'ilosc': i['ilosc'], 'cena_netto_calosc': netto,
            'vat_proc': int(i['stawka_VAT']), 'kwota_vat': round(brutto - netto, 2), 
            'wartosc_brutto': brutto, 'cena_jedn_brutto': i['cena_brutto']
        })
        total_netto += netto
        total_vat += round(brutto - netto, 2)

    context = {'faktura': faktura, 'items': items, 'total_netto': round(total_netto, 2), 'total_vat': round(total_vat, 2), 'total_brutto': faktura['kwota_brutto']}
    template = 'pdf_faktura.html' if 'Faktura' in faktura['typ'] else 'pdf_paragon.html'
    rendered = render_template(template, **context)
    
    path_wk = r'C:\Program Files (x86)\wkhtmltopdf\bin\wkhtmltopdf.exe'
    try:
        pdf = pdfkit.from_string(rendered, False, configuration=pdfkit.configuration(wkhtmltopdf=path_wk), options={'encoding': "UTF-8", 'no-outline': None})
        return send_file(BytesIO(pdf), as_attachment=True, download_name=f"Dokument_{id_faktury}.pdf")
    except: return "Błąd wkhtmltopdf"

@app.route('/raporty')
def raporty():
    if session.get('role') != 'admin': return redirect(url_for('login'))
    return render_template('raporty.html', dzisiaj=date.today().strftime('%Y-%m-%d'))

@app.route('/generuj_raport_dzienny', methods=['POST'])
def generuj_raport_dzienny():
    if session.get('role') != 'admin': return redirect(url_for('login'))
    wybrana_data = request.form['data_raportu']
    conn = get_db_connection()
    summary = conn.execute("SELECT COUNT(f.id_faktury) as liczba, COALESCE(SUM(f.kwota_brutto), 0) as suma, MIN(z.godzina) as start, MAX(z.godzina) as koniec FROM Faktura f JOIN Zamowienie z ON f.id_zamowienia = z.id_zamowienia WHERE f.data_wystawienia = ?", (wybrana_data,)).fetchone()
    payments_db = conn.execute("SELECT z.metoda_platnosci, COUNT(*), SUM(f.kwota_brutto) FROM Faktura f JOIN Zamowienie z ON f.id_zamowienia = z.id_zamowienia WHERE f.data_wystawienia = ? GROUP BY z.metoda_platnosci", (wybrana_data,)).fetchall()
    
    platnosci = {'gotowka': 0, 'gotowka_ilosc': 0, 'karta': 0, 'karta_ilosc': 0, 'blik': 0, 'blik_ilosc': 0}
    for row in payments_db:
        m = row[0].lower()
        if 'got' in m: platnosci['gotowka'], platnosci['gotowka_ilosc'] = row[2], row[1]
        elif 'karta' in m: platnosci['karta'], platnosci['karta_ilosc'] = row[2], row[1]
        elif 'blik' in m: platnosci['blik'], platnosci['blik_ilosc'] = row[2], row[1]

    top = []
    for r in conn.execute("SELECT p.nazwa, SUM(zp.ilosc) as cnt, SUM(zp.ilosc*p.cena_brutto) as val FROM Zamowienie_produktu zp JOIN Zamowienie z ON zp.id_zamowienia=z.id_zamowienia JOIN Produkt p ON zp.id_produktu=p.id_produktu WHERE z.data_zamowienia=? GROUP BY p.nazwa ORDER BY cnt DESC LIMIT 5", (wybrana_data,)).fetchall():
        top.append({'nazwa': r[0], 'ilosc': r[1], 'przychod': r[2]})

    kasjerzy = ", ".join([f"{k[0]} {k[1]}" for k in conn.execute("SELECT DISTINCT p.imie, p.nazwisko FROM Zamowienie z JOIN Pracownik p ON z.id_kasjera=p.id_pracownika WHERE z.data_zamowienia=?", (wybrana_data,)).fetchall()]) or "Brak"
    conn.close()

    context = {
        'data_raportu': datetime.strptime(wybrana_data, '%Y-%m-%d').strftime('%d.%m.%Y'),
        'teraz': datetime.now().strftime('%d.%m.%Y %H:%M'),
        'liczba_transakcji': summary['liczba'], 'laczna_sprzedaz': summary['suma'],
        'srednia_wartosc': (summary['suma']/summary['liczba']) if summary['liczba'] else 0,
        'platnosci': platnosci, 'top_produkty': top, 'pracownicy': kasjerzy,
        'godziny_pracy': f"{summary['start']} – {summary['koniec']}" if summary['start'] else "Brak"
    }
    
    rendered = render_template('pdf_raport_dzienny.html', **context)
    path_wk = r'C:\Program Files (x86)\wkhtmltopdf\bin\wkhtmltopdf.exe'
    try:
        pdf = pdfkit.from_string(rendered, False, configuration=pdfkit.configuration(wkhtmltopdf=path_wk), options={'encoding': "UTF-8", 'no-outline': None})
        return send_file(BytesIO(pdf), as_attachment=True, download_name=f"Raport_{wybrana_data}.pdf")
    except: return "Błąd wkhtmltopdf"

@app.route('/reklamacje_kasjer', methods=['GET', 'POST'])
def reklamacje_kasjer():
    if session.get('role') != 'kasjer': return redirect(url_for('login'))
    conn = get_db_connection()
    if request.method == 'POST':
        if conn.execute("SELECT 1 FROM Faktura WHERE id_faktury=?", (request.form['id_faktury'],)).fetchone():
            conn.execute("INSERT INTO Reklamacja (id_faktury, data_zgloszenia, powod, opis_szczegolowy, status) VALUES (?, date('now'), ?, ?, 'Oczekująca')", (request.form['id_faktury'], request.form['powod'], request.form['opis']))
            conn.commit()
            flash('Zgłoszono reklamację.', 'success')
        else: flash('Błędne ID faktury.', 'error')
    trans = conn.execute("SELECT * FROM Faktura ORDER BY id_faktury DESC LIMIT 20").fetchall()
    conn.close()
    return render_template('reklamacje_kasjer.html', transakcje=trans)

@app.route('/reklamacje_admin')
def reklamacje_admin():
    if session.get('role') != 'admin': return redirect(url_for('login'))
    conn = get_db_connection()
    reklamacje = conn.execute("SELECT r.*, f.kwota_brutto, f.typ FROM Reklamacja r JOIN Faktura f ON r.id_faktury=f.id_faktury ORDER BY r.status, r.data_zgloszenia DESC").fetchall()
    conn.close()
    return render_template('reklamacje_admin.html', reklamacje=reklamacje)

@app.route('/decyzja_reklamacji/<int:id_reklamacji>', methods=['POST'])
def decyzja_reklamacji(id_reklamacji):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    conn = get_db_connection()
    conn.execute("UPDATE Reklamacja SET status=?, decyzja_admina=? WHERE id_reklamacji=?", (request.form['decyzja'], request.form.get('komentarz_admina', ''), id_reklamacji))
    conn.commit()
    conn.close()
    return redirect(url_for('reklamacje_admin'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=80, debug=True)