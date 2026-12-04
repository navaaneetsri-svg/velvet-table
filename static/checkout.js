
const cart = JSON.parse(localStorage.getItem("velvetCart")) || [];

const total = cart.reduce(
    (sum, item) => sum + item.price * item.quantity, 0
);

document.getElementById("checkout-total").textContent =
    "₹" + total.toLocaleString("en-IN");

if (cart.length === 0) {
    alert("Your cart is empty!");
    window.location.href = "/";
}

document.getElementById("checkout-form").addEventListener("submit", async function(event) {
    event.preventDefault();

    if (cart.length === 0) {
        alert("Your cart is empty!");
        return;
    }

    const order = {
        name: document.getElementById("customer-name").value,
        phone: document.getElementById("customer-phone").value,
        email: document.getElementById("customer-email").value,
        address: document.getElementById("customer-address").value,
        payment: document.getElementById("payment-method").value,
        items: cart,
        total: total
    };

    try {
        const response = await fetch("/place-order", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(order)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Order failed");
        }

        localStorage.removeItem("velvetCart");
        window.location.href = "/order-confirmation";

    } catch (error) {
        alert(error.message);
    }
});
