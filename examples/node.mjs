import { convert, toMessages } from "mdto-messages";

console.log(convert("**Ship** today", "whatsapp").text);
console.log(JSON.stringify(toMessages("**Ship** today", "telegram").messages));
