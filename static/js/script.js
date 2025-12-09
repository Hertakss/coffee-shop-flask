let cart = [];

function addToCart(id, name, price) {
    let existingItem = cart.find(item => item.id === id);
    if (existingItem) {
        existingItem.quantity += 1;
    } else {
        cart.push({ id: id, name: name, price: price, quantity: 1 });
    }
    updateCartDisplay();
}

function updateCartDisplay() {
    let table = document.getElementById('cart-items');
    let totalSpan = document.getElementById('cart-total');
    table.innerHTML = '';
    let total = 0;

    cart.forEach((item, index) => {
        let row = table.insertRow();
        let sumItem = item.price * item.quantity;
        total += sumItem;

        row.innerHTML = `
            <td>${item.name}</td>
            <td>${item.quantity}x</td>
            <td>${sumItem.toFixed(2)}</td>
            <td><button onclick="removeFromCart(${index})" style="color:red; border:none; background:none; cursor:pointer;">X</button></td>
        `;
    });

    totalSpan.innerText = total.toFixed(2);
}

function removeFromCart(index) {
    cart.splice(index, 1);
    updateCartDisplay();
}


function submitOrder(method) {
    if (cart.length === 0) {
        alert("Koszyk jest pusty!");
        return;
    }

    let orderData = {
        items: cart,
        payment_method: method,
        total: parseFloat(document.getElementById('cart-total').innerText)
    };

    fetch('/api/zloz_zamowienie', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(orderData),
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert('Zamówienie przyjęte! ID: ' + data.order_id);
            cart = []; 
            updateCartDisplay();
        } else {
            alert('Błąd: ' + data.message);
        }
    })
    .catch((error) => {
        console.error('Error:', error);
        alert('Wystąpił błąd komunikacji z serwerem.');
    });
}