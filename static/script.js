
let cart = JSON.parse(localStorage.getItem("velvetCart")) || [];

function saveCart() {
    localStorage.setItem("velvetCart", JSON.stringify(cart));
}

function addToCart(name, price) {
    const existingItem = cart.find(item => item.name === name);

    if (existingItem) {
        existingItem.quantity++;
    } else {
        cart.push({ name, price, quantity: 1 });
    }

    updateCart();
}

function changeQuantity(name, amount) {
    const item = cart.find(item => item.name === name);

    if (!item) return;

    item.quantity += amount;

    if (item.quantity <= 0) {
        cart = cart.filter(item => item.name !== name);
    }

    updateCart();
}

function removeItem(name) {
    cart = cart.filter(item => item.name !== name);
    updateCart();
}

function updateCart() {
    const count = cart.reduce((sum, item) => sum + item.quantity, 0);
    const total = cart.reduce((sum, item) => sum + item.price * item.quantity, 0);

    document.getElementById("cart-count").textContent =
        count + (count === 1 ? " item" : " items");

    document.getElementById("cart-total").textContent =
        "₹" + total.toLocaleString("en-IN");

    document.getElementById("panel-total").textContent =
        "₹" + total.toLocaleString("en-IN");

    const cartItems = document.getElementById("cart-items");

    if (cart.length === 0) {
        cartItems.innerHTML = "<p>Your cart is empty. Add something delicious!</p>";
    } else {
        cartItems.innerHTML = cart.map(item => `
            <div class="cart-item">
                <div>
                    <strong>${item.name}</strong>
                    <p>₹${item.price} × ${item.quantity}</p>
                    <button onclick="removeItem('${item.name}')">Remove</button>
                </div>

                <div class="cart-item-controls">
                    <button onclick="changeQuantity('${item.name}', -1)">−</button>
                    <span>${item.quantity}</span>
                    <button onclick="changeQuantity('${item.name}', 1)">+</button>
                </div>
            </div>
        `).join("");
    }

    saveCart();
}

function showCart() {
    document.getElementById("cart-panel").classList.add("active");
}

function closeCart() {
    document.getElementById("cart-panel").classList.remove("active");
}

updateCart();

function checkout() {
    if (cart.length === 0) {
        alert("Your cart is empty!");
        return;
    }

    window.location.href = "/checkout";
}