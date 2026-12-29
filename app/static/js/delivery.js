"use strict";
const form = document.getElementById("delivery-form");
const choice = () => form.querySelector("input[name=choice]:checked").value;
const fields = document.getElementById("new-address");
function refresh(){ fields.hidden = choice() !== "new"; document.getElementById("address").required = !fields.hidden; }
form.addEventListener("change", refresh); refresh();
form.addEventListener("submit", async event => {
 event.preventDefault(); const button = form.querySelector("button"); if(button.disabled) return; button.disabled=true;
 const message=document.getElementById("delivery-message");
 try { const body = choice() === "new" ? {address:document.getElementById("address").value,label:document.getElementById("label").value,save:document.getElementById("save").checked} : {address_id:Number(choice())};
 const response=await fetch(`/checkout/${form.dataset.cart}/delivery`,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
 const result=await response.json(); if(!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Unable to select address.");
 const url=new URL("/checkout/payment",location.origin); url.searchParams.set("cart_id",form.dataset.cart); const source=new URLSearchParams(location.search).get("source"); if(["chat","voice"].includes(source)) url.searchParams.set("source",source); location.assign(url);
 } catch(error){message.textContent=error.message;button.disabled=false;}
});