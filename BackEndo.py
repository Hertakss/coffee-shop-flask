import FreeSimpleGUI as sg
import pandas as pd
import os
import sqlite3

sg.theme("LightBlue2")

DB_NAME = 'coffee_baza_danych.db'

NAZWY_TABEL_PL = {
    'Transakcja': 'Transakcje Sprzedaży',
    'Pozycja_transakcji': 'Pozycje Transakcji',
    'Produkt': 'Produkty (Menu)',
    'Produkt_magazynowy': 'Magazyn - Produkty',
    'Dostawca': 'Baza Dostawców',
    'Zamowienie_dostawcy': 'Zamówienia u Dostawców',
    'Pozycja_zamowienia': 'Szczegóły Zamówień',
    'Inwentaryzacja': 'Inwentaryzacja',
    'Faktura': 'Faktury VAT',
    'Paragon': 'Paragony Fiskalne'
}

SLOWNIK_ZAWARTOSCI = {
    'Cash': 'Gotówka',
    'Card': 'Karta',
    'Blik': 'Blik',
    'Online': 'Online',
    'Paid': 'Opłacone',
    'Pending': 'Oczekuje',
    'Yes': 'Tak',
    'No': 'Nie',
    'in progress': 'W realizacji',
    'completed': 'Zakończone'
}

def get_db_path():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, DB_NAME)

def get_raw_table_name(display_name):
    """
    Funkcja pomocnicza: Znajduje nazwę techniczną tabeli na podstawie ładnej nazwy.
    Np. wejście: 'Produkty (Menu)' -> wyjście: 'Produkt'
    """
    for raw_name, pretty_name in NAZWY_TABEL_PL.items():
        if pretty_name == display_name:
            return raw_name
    return display_name

def get_pretty_table_name(raw_name):
    """
    Funkcja pomocnicza: Zamienia nazwę z bazy na ładną polską nazwę.
    """
    return NAZWY_TABEL_PL.get(raw_name, raw_name)

def get_all_table_names_pretty():
    """Pobiera tabele z bazy i od razu tłumaczy je na polski do listy rozwijanej."""
    db_path = get_db_path()
    if not os.path.exists(db_path):
        return []
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        raw_tables = [t for t in tables if not t.startswith('sqlite_')]
        pretty_tables = [get_pretty_table_name(t) for t in raw_tables]
        return pretty_tables
        
    except Exception as e:
        sg.popup_error(f"Błąd odczytu struktury bazy: {e}")
        return []

def load_table_data(display_name):
    """Pobiera dane na podstawie ŁADNEJ nazwy wybranej przez użytkownika."""
    db_path = get_db_path()
    
    table_name_sql = get_raw_table_name(display_name)
    
    try:
        conn = sqlite3.connect(db_path)
        query = f"SELECT * FROM {table_name_sql}"
        df = pd.read_sql_query(query, conn)
        conn.close()
        return df
    except Exception as e:
        sg.popup_error(f"Błąd pobierania danych z tabeli '{table_name_sql}':\n{e}")
        return pd.DataFrame()

def translate_content(df):
    if df.empty:
        return df
    return df.replace(SLOWNIK_ZAWARTOSCI)

def prepare_data_with_numbering(df):
    if df.empty:
        return [], []
    
    df_display = df.copy()
    df_display.insert(0, 'Lp.', range(1, len(df_display) + 1))
    
    headings = df_display.columns.tolist()
    data = df_display.values.tolist()
    
    return headings, data

def create_window(pretty_table_list, current_headings, current_data, selected_pretty_name):
    if not current_headings:
        current_headings = ['Dane']
        current_data = [[]]

    layout = [
        [sg.Text('System Zarządzania Kawiarnią', font=('Arial', 16, 'bold'))],
        [sg.HorizontalSeparator()],
        
        [sg.Text("Wybierz moduł:"), 
         sg.Combo(pretty_table_list, default_value=selected_pretty_name, key='-COMBO-', size=(30, 1), readonly=True),
         sg.Button('Wczytaj / Odśwież'), 
         sg.Button('Wyjdź')],
        
        [sg.Text(f'Aktualny widok: {selected_pretty_name}', key='-TITLE-', font=('Arial', 10, 'italic'))],
        
        [sg.Table(values=current_data, 
                 headings=current_headings, 
                 auto_size_columns=False,
                 def_col_width=15,
                 display_row_numbers=False,
                 justification='left',
                 num_rows=15,
                 key='-TABLE-',
                 enable_events=True,
                 expand_x=True,
                 expand_y=True)],
                 
        [sg.Text(f'Liczba rekordów: {len(current_data)}', key='-STATUS-', size=(50,1))]
    ]
    
    return sg.Window('Zarządzanie Kawiarnią', layout, finalize=True, resizable=True)

def main():
    pretty_table_list = get_all_table_names_pretty()
    
    if not pretty_table_list:
        sg.popup_error("Nie wykryto żadnych tabel w bazie lub brak pliku!")
        return

    current_pretty_table = pretty_table_list[0]
    
    df = load_table_data(current_pretty_table)
    df = translate_content(df)
    current_headings, current_data = prepare_data_with_numbering(df)

    window = create_window(pretty_table_list, current_headings, current_data, current_pretty_table)

    while True:
        event, values = window.read()
        
        if event in (sg.WIN_CLOSED, 'Wyjdź'):
            break
            
        elif event == 'Wczytaj / Odśwież':
            selected_pretty = values['-COMBO-']
            
            if selected_pretty:
                df = load_table_data(selected_pretty)
                df = translate_content(df)
                
                new_headings, new_data = prepare_data_with_numbering(df)
                
                window.close()
                window = create_window(pretty_table_list, new_headings, new_data, selected_pretty)
            else:
                sg.popup("Wybierz tabelę z listy!")

    window.close()

if __name__ == '__main__':
    main()