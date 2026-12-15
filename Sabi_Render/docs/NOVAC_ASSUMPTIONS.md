# Novac hosted checkout

The local server uses the [checkout guide](https://developer.novacpayment.com/docs/accept-payment/checkout/create-checkout-with-transaction-reference) and [verification guide](https://developer.novacpayment.com/docs/accept-payment/manage-payment/verify-transaction). It creates a reference before initiating checkout. Only a successful server verification of that reference, domain, NGN currency and requested amount can credit held funds. The return page is informational.

Assumptions awaiting test-account confirmation include test key prefixes nc_testpk_ and nc_testsk_, the test domain value test, checkout.novacpayment.com as the hosted URL, acceptance of loopback return URLs, optional phone, and major currency units. Sabi posts whole naira prices and stores integer kobo. A network failure reuses the reference. An ambiguous initiation may require manual reconciliation. No automatic retry creates a new order.

The [webhook guide](https://developer.novacpayment.com/docs/api-basics/webhooks) did not establish a signature algorithm or signing header. Inbound webhooks are disabled pending confirmation. Verify manually in My jobs. Do not expose the demo server through a tunnel.

Test ledger release allocates 8% to fees and 1% to insurance. The remainder credits a worker payable. This does not transfer money to a bank. Payouts, refunds, reversals, reconciliation and live mode are outside this test checkout. Never use production keys or real customer details in the demo.
