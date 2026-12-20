(async function(){
  const title=document.getElementById("title"), status=document.getElementById("status"), back=document.getElementById("back");
  try {const page=await PFCloud.completeGoogle(); location.replace(page);}
  catch(error){title.textContent="Sign-in not completed";status.textContent=error.message||"Please try again.";back.classList.add("show");}
})();