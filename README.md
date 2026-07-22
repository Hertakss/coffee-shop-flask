System POS do zarządzania kawiarnią to kompleksowa aplikacja internetowa stworzona z myślą o sprawnym zarządzaniu punktem gastronomicznym. System umożliwia pełną obsługę procesu sprzedaży, automatyczną generację dokumentów finansowych i raportów PDF, dynamiczne zarządzanie stanami magazynowymi oraz moduły dla pracowników i kadry menedżerskiej.

Aplikacja opiera się na podziale ról użytkowników:

1. Terminal Sprzedażowy
   - Koszyk dynamiczny
   - Integracja ze stanem magazynowym
   - Wybór dokumentu sprzedaży
   - Metody płatności
   - Generowanie PDF
2. Panel kuchni i szyba inwentaryzacja
   - Kolejka zamówień w toku
   - Korekta i inwentaryzacja magazynu
3. Magazyn, reklamacje i kadry
   - Kontrola partii
   - Centrum reklamacji
   - Zarządzanie personelem
4. Administracja i raportowanie
   - Raport dzienny w PDF
   - Historia transakcji

Do napisania aplikacji został wykorzystany Python/Flask, HTML5, CSS3, Jinja2 Template Engine oraz szablony dedykowane HTML/CSS renderowane do plików PDF.

Aby uruchomić projekt lokalnie, trzeba posiadać wersję Python 3.10+ oraz menadżer pakietów pip.

1. Klonujemy repozytorium: git clone [https://github.com/Hertakss/coffee-shop-flask.git](https://github.com/Hertakss/coffee-shop-flask.git)
cd coffee-shop-flask
2. Instalujemy wymagane zależności: pip install -r requirements.txt
3. Uruchamiamy aplikację: python app.py
4. Otwieramy przeglądarkę i wchodzimy na adres: http://127.0.0.1:5000
