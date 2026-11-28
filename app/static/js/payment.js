(function () {
    "use strict";

    let paymentInProgress = false;

    async function readJson(response) {
        const data = await response.json();

        if (!response.ok) {
            const detail = data.detail;

            throw new Error(
                typeof detail === "string"
                    ? detail
                    : "Payment request failed."
            );
        }

        return data;
    }

    function startCheckout(cartId, callbacks = {}) {
        return new Promise(async (resolve, reject) => {

            if (paymentInProgress) {
                reject(new Error("A payment is already in progress."));
                return;
            }

            if (!Number.isInteger(cartId) || cartId <= 0) {
                reject(new Error("Invalid cart ID."));
                return;
            }

            if (typeof window.Razorpay !== "function") {
                reject(new Error("Razorpay Checkout is not loaded."));
                return;
            }

            paymentInProgress = true;

            let settled = false;

            function finish(result, error = null) {
                if (settled) return;

                settled = true;
                paymentInProgress = false;

                if (error) {
                    callbacks.onError?.(error);
                    reject(error);
                } else {
                    resolve(result);
                }
            }

            try {
                callbacks.onStatus?.("Preparing secure payment...");
                const snapshotElement = document.getElementById(
    "checkout-snapshot"
);

if (!snapshotElement) {
    throw new Error(
        "Checkout information is missing. Refresh the payment page."
    );
}

const checkoutSnapshot = JSON.parse(
    snapshotElement.textContent
);

if (
    !checkoutSnapshot ||
    checkoutSnapshot.cart_id !== cartId
) {
    throw new Error(
        "Checkout information is invalid. Review your cart again."
    );
}

                const response = await fetch("/payments/create", {
                    method: "POST",
                    credentials: "same-origin",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
    cart_id: cartId,
    checkout_snapshot: checkoutSnapshot,
    delivery_address: JSON.parse(document.getElementById("delivery-snapshot").textContent)
})
                });

                const data = await readJson(response);

                if (!data.key_id || !data.key_id.startsWith("rzp_test_")) {
                    throw new Error("Only Razorpay test payments are permitted.");
                }

                const options = {
                    key: data.key_id,
                    amount: data.amount,
                    currency: data.currency,
                    name: "PharmAgent",
                    description: "Medicine Order Payment",
                    order_id: data.razorpay_order_id,

                    handler: async function (paymentResponse) {
                        callbacks.onStatus?.(
                            "Verifying payment with PharmAgent..."
                        );

                        try {
                            const verifyResponse = await fetch(
                                "/payments/verify",
                                {
                                    method: "POST",
                                    credentials: "same-origin",
                                    headers: {
                                        "Content-Type": "application/json"
                                    },
                                    body: JSON.stringify(paymentResponse)
                                }
                            );

                            const result = await readJson(verifyResponse);

                            if (!["SUCCESS", "ALREADY_VERIFIED", "PENDING"].includes(result.decision)) {
                                throw new Error(
                                    result.message ||
                                    "Payment verification requires further review."
                                );
                            }



                            callbacks.onSuccess?.(result);
                            finish(result);

                        } catch (error) {
                            finish(null, error);
                        }
                    },

                    modal: {
                        ondismiss: function () {
                            finish(
                                null,
                                new Error("Payment window was closed.")
                            );
                        }
                    },

                    theme: {
                        color: "#16866b"
                    }
                };

                const razorpay = new window.Razorpay(options);

                razorpay.on("payment.failed", function (response) {
                    const description =
                        response?.error?.description ||
                        "Payment failed.";

                    finish(null, new Error(description));
                });

                callbacks.onStatus?.("Opening secure payment window...");

                razorpay.open();

            } catch (error) {
                finish(null, error);
            }
        });
    }

    window.PharmAgentPayment = {
        startCheckout
    };

})();