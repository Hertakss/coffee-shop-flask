import sqlite3
import os
from datetime import datetime, date, timedelta
from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash

app = Flask(__name__)
app.secret_key = 'tajny_klucz_sesji_coffee_seller'
app.permanent_session_lifetime = timedelta(days=7)

@app.after_request
def add_header(response):
    """
    Blokuje zapisywanie stron w pamięci przeglądarki.
    Po wylogowaniu kliknięcie 'Wstecz' wymusi przeładowanie strony 
    i przekieruje na logowanie.
    """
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

def aktualizuj_strukture_bazy():
    """Sprawdza i dodaje brakujące kolumny w bazie danych."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        try:
            cursor.execute("SELECT nip FROM Faktura LIMIT 1")
        except sqlite3.OperationalError:
            print("Aktualizacja bazy: Dodawanie kolumn do tabeli Faktura...")
            conn.execute("ALTER TABLE Faktura ADD COLUMN nip VARCHAR(20)")
            conn.execute("ALTER TABLE Faktura ADD COLUMN nazwa_klienta VARCHAR(200)")
            conn.execute("ALTER TABLE Faktura ADD COLUMN adres VARCHAR(200)")

        try:
            cursor.execute("SELECT metoda_platnosci FROM Zamowienie LIMIT 1")
        except sqlite3.OperationalError:
            print("Aktualizacja bazy: Dodawanie kolumny metoda_platnosci do Zamowienie...")
            conn.execute("ALTER TABLE Zamowienie ADD COLUMN metoda_platnosci VARCHAR(50)")
            
        conn.commit()
    finally:
        conn.close()

with app.app_context():
    aktualizuj_strukture_bazy()


@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        session.permanent = True
        username = request.form.get('username')
        password = request.form.get('password') 
        
        if username.lower() == 'wlasciciel':
            session['role'] = 'admin'
            return redirect(url_for('dashboard_admin'))
        elif username.lower() == 'kasjer':
            session['role'] = 'kasjer'
            return redirect(url_for('dashboard_kasjer'))
        elif 'kuchni' in username.lower():
            session['role'] = 'pracownik'
            return redirect(url_for('dashboard_pracownik'))
        else:
            return render_template('login.html', error="Nieznany użytkownik")
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/dashboard/kasjer')
def dashboard_kasjer():
    if session.get('role') is None:
        return redirect(url_for('login'))
    return render_template('dashboard_kasjer.html')

@app.route('/dashboard/pracownik')
def dashboard_pracownik():
    if session.get('role') is None:
        return redirect(url_for('login'))
    return render_template('dashboard_pracownik.html')

@app.route('/dashboard/admin')
def dashboard_admin():
    if session.get('role') is None:
        return redirect(url_for('login'))
    return render_template('dashboard_admin.html')


@app.route('/pos')
def pos():
    if session.get('role') is None: return redirect(url_for('login'))
    conn = get_db_connection()
    query = """
        SELECT 
            p.id_produktu, 
            p.nazwa AS nazwa, 
            p.kategoria, 
            p.cena_brutto,
            COALESCE(SUM(m.ilosc), 0) as ilosc_w_magazynie
        FROM Produkt p
        LEFT JOIN Magazyn m ON p.id_produktu = m.id_produktu
        GROUP BY p.id_produktu, p.nazwa, p.kategoria, p.cena_brutto
        ORDER BY p.nazwa
    """
    produkty = conn.execute(query).fetchall()
    conn.close()
    return render_template('pos.html', produkty=produkty)

@app.route('/magazyn')
def magazyn():
    if session.get('role') is None: return redirect(url_for('login'))
    conn = get_db_connection()
    query = """
        SELECT 
            m.id_magazynu,
            p.nazwa AS nazwa,
            m.ilosc,
            m.data_waznosci
        FROM Magazyn m
        JOIN Produkt p ON m.id_produktu = p.id_produktu
        ORDER BY m.data_waznosci ASC
    """
    stany = conn.execute(query).fetchall()
    conn.close()

    role = session.get('role')
    if role == 'kasjer':
        powrot_url = url_for('dashboard_kasjer')
    elif role == 'pracownik':
        powrot_url = url_for('dashboard_pracownik')
    else:
        powrot_url = url_for('dashboard_admin')

    return render_template('magazyn.html', stany=stany, powrot_url=powrot_url)

@app.route('/faktury')
def faktury():
    if session.get('role') is None: return redirect(url_for('login'))
    conn = get_db_connection()
    try:
        query = "SELECT * FROM Faktura ORDER BY data_wystawienia DESC"
        faktury_list = conn.execute(query).fetchall()
    except sqlite3.OperationalError:
        faktury_list = []
    conn.close()
    
    role = session.get('role')
    if role == 'kasjer':
        powrot_url = url_for('dashboard_kasjer')
    elif role == 'pracownik':
        powrot_url = url_for('dashboard_pracownik')
    else:
        powrot_url = url_for('dashboard_admin')
    
    return render_template('faktury.html', faktury=faktury_list, powrot_url=powrot_url)

@app.route('/pracownicy')
def pracownicy():
    if session.get('role') != 'admin': return redirect(url_for('login'))
    conn = get_db_connection()
    pracownicy_list = conn.execute("SELECT * FROM Pracownik").fetchall()
    conn.close()
    return render_template('pracownicy.html', pracownicy=pracownicy_list)

@app.route('/raporty')
def raporty():
    if session.get('role') != 'admin': return redirect(url_for('login'))
    return "<h1>Generowanie raportów PDF w budowie...</h1><a href='/dashboard/admin'>Powrót</a>"


@app.route('/dodaj_produkt', methods=['GET', 'POST'])
def dodaj_produkt():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))

    if request.method == 'POST':
        try:
            nazwa = request.form['nazwa']
            kategoria = request.form['kategoria']
            cena_brutto = float(request.form['cena_brutto'])
            stawka_vat = float(request.form['stawka_vat'])
            ilosc = int(request.form['ilosc'])
            data_waznosci = request.form['data_waznosci']

            cena_netto = round(cena_brutto / (1 + stawka_vat/100), 2)

            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO Produkt (nazwa, kategoria, cena_netto, stawka_VAT, cena_brutto)
                VALUES (?, ?, ?, ?, ?)
            """, (nazwa, kategoria, cena_netto, stawka_vat, cena_brutto))
            new_id = cur.lastrowid
            cur.execute("""
                INSERT INTO Magazyn (id_produktu, ilosc, data_waznosci)
                VALUES (?, ?, ?)
            """, (new_id, ilosc, data_waznosci))
            conn.commit()
            conn.close()
            flash(f'Sukces! Produkt "{nazwa}" został dodany.', 'success')
            return redirect(url_for('magazyn'))
        except Exception as e:
            flash(f'Błąd: {str(e)}', 'error')

    return render_template('dodaj_produkt.html')

@app.route('/dodaj_pracownika', methods=['GET', 'POST'])
def dodaj_pracownika():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))

    if request.method == 'POST':
        try:
            imie = request.form['imie']
            nazwisko = request.form['nazwisko']
            stanowisko = request.form['stanowisko']
            email = request.form['email']
            telefon = request.form['telefon']
            data_zatrudnienia = request.form['data_zatrudnienia']
            efektywnosc_ocena = 5 

            conn = get_db_connection()
            conn.execute("""
                INSERT INTO Pracownik (imie, nazwisko, stanowisko, email, telefon, data_zatrudnienia, efektywnosc_ocena)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (imie, nazwisko, stanowisko, email, telefon, data_zatrudnienia, efektywnosc_ocena))
            conn.commit()
            conn.close()
            flash(f'Sukces! Pracownik {imie} {nazwisko} dodany.', 'success')
            return redirect(url_for('pracownicy'))
        except Exception as e:
            flash(f'Błąd: {str(e)}', 'error')

    return render_template('dodaj_pracownika.html')


@app.route('/zamowienia_kuchnia')
def zamowienia_kuchnia():
    if session.get('role') is None: return redirect(url_for('login'))
    conn = get_db_connection()
    query = """
        SELECT 
            z.id_zamowienia,
            z.godzina,
            p.nazwa,
            zp.ilosc
        FROM Zamowienie z
        JOIN Zamowienie_produktu zp ON z.id_zamowienia = zp.id_zamowienia
        JOIN Produkt p ON zp.id_produktu = p.id_produktu
        WHERE z.data_zamowienia = date('now')
        ORDER BY z.id_zamowienia DESC
    """
    raw_data = conn.execute(query).fetchall()
    conn.close()

    zamowienia = {}
    for row in raw_data:
        id_zam = row['id_zamowienia']
        if id_zam not in zamowienia:
            zamowienia[id_zam] = {
                'id': id_zam,
                'godzina': row['godzina'],
                'produkty': []
            }
        zamowienia[id_zam]['produkty'].append({
            'nazwa': row['nazwa'],
            'ilosc': row['ilosc']
        })

    return render_template('zamowienia_kuchnia.html', zamowienia=zamowienia)

@app.route('/aktualizuj_magazyn', methods=['GET', 'POST'])
def aktualizuj_magazyn():
    if session.get('role') not in ['pracownik', 'admin']:
        return redirect(url_for('login'))

    conn = get_db_connection()

    if request.method == 'POST':
        try:
            for key, value in request.form.items():
                if key.startswith('ilosc_'):
                    id_magazynu = key.split('_')[1]
                    nowa_ilosc = int(value)
                    conn.execute("UPDATE Magazyn SET ilosc = ? WHERE id_magazynu = ?", (nowa_ilosc, id_magazynu))
            conn.commit()
            flash('Pomyślnie zaktualizowano stany magazynowe!', 'success')
        except Exception as e:
            conn.rollback()
            flash(f'Wystąpił błąd: {str(e)}', 'error')
        return redirect(url_for('aktualizuj_magazyn'))

    query = """
        SELECT m.id_magazynu, p.nazwa, m.ilosc, m.data_waznosci
        FROM Magazyn m JOIN Produkt p ON m.id_produktu = p.id_produktu
        ORDER BY p.nazwa ASC, m.data_waznosci ASC
    """
    stany = conn.execute(query).fetchall()
    conn.close()
    return render_template('aktualizuj_magazyn.html', stany=stany)

@app.route('/usun_zamowienie/<int:id_zamowienia>', methods=['POST'])
def usun_zamowienie(id_zamowienia):
    if session.get('role') not in ['pracownik', 'admin']:
        return redirect(url_for('login'))

    conn = get_db_connection()
    try:
        conn.execute("DELETE FROM Zamowienie_produktu WHERE id_zamowienia = ?", (id_zamowienia,))
        conn.execute("DELETE FROM Faktura WHERE id_zamowienia = ?", (id_zamowienia,))
        conn.execute("DELETE FROM Zamowienie WHERE id_zamowienia = ?", (id_zamowienia,))
        conn.commit()
        flash(f'Zamówienie #{id_zamowienia} zostało wydane i usunięte.', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Nie udało się usunąć: {str(e)}', 'error')
    finally:
        conn.close()
    return redirect(url_for('zamowienia_kuchnia'))


@app.route('/api/zloz_zamowienie', methods=['POST'])
def zloz_zamowienie():
    data = request.get_json()
    items = data.get('items')
    
    typ_dokumentu = data.get('doc_type')   
    metoda_platnosci = data.get('payment_method')
    dane_faktury = data.get('invoice_data', {}) 
    
    if not items:
        return jsonify({'success': False, 'message': 'Koszyk jest pusty'})

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        current_date = date.today().strftime('%Y-%m-%d')
        current_time = datetime.now().strftime('%H:%M:%S')
        
        cursor.execute('''
            INSERT INTO Zamowienie (data_zamowienia, godzina, id_kasjera, metoda_platnosci)
            VALUES (?, ?, ?, ?)
        ''', (current_date, current_time, 1, metoda_platnosci))
        
        zamowienie_id = cursor.lastrowid
        suma_brutto = 0.0

        for item in items:
            product_id = item['id']
            qty = item['quantity']
            cena = item['price']
            suma_brutto += (cena * qty)
            
            cursor.execute('''
                INSERT INTO Zamowienie_produktu (id_zamowienia, id_produktu, ilosc)
                VALUES (?, ?, ?)
            ''', (zamowienie_id, product_id, qty))
            
            cursor.execute('''
                UPDATE Magazyn SET ilosc = ilosc - ? WHERE id_produktu = ?
            ''', (qty, product_id))

        kwota_netto = round(suma_brutto / 1.23, 2)
        
        if typ_dokumentu == 'faktura':
            nazwa_typu = 'Faktura VAT'
            nip = dane_faktury.get('nip')
            klient = dane_faktury.get('nazwa')
            adres = dane_faktury.get('adres')
        else:
            nazwa_typu = 'Paragon'
            nip = None
            klient = None
            adres = None

        cursor.execute('''
            INSERT INTO Faktura (id_zamowienia, data_wystawienia, kwota_netto, kwota_brutto, typ, status, nip, nazwa_klienta, adres)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (zamowienie_id, current_date, kwota_netto, suma_brutto, nazwa_typu, 1, nip, klient, adres))
        
        conn.commit()
        return jsonify({'success': True, 'order_id': zamowienie_id, 'message': 'Transakcja zakończona pomyślnie'})
    
    except Exception as e:
        conn.rollback()
        print(f"Błąd: {e}")
        return jsonify({'success': False, 'message': str(e)})
    finally:
        conn.close()

if __name__ == '__main__':
    app.run(debug=True)