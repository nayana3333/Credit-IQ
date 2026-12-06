import { LogOut } from "lucide-react";

function DetailRow({ label, value }) {
  return (
    <div className="flex items-center justify-between border-b border-[#F7F5F0] py-3 text-sm last:border-0">
      <span className="text-[#737373]">{label}</span>
      <span className="font-medium text-[#111111]">{value}</span>
    </div>
  );
}

export default function Profile() {
  let user = {};
  try {
    user = JSON.parse(localStorage.getItem("user") || "{}");
  } catch {
    user = {};
  }
  const email = user.email || localStorage.getItem("user_email") || "Unknown";
  const name = user.name || email.split("@")[0];

  const signOut = () => {
    ["token", "user", "user_email"].forEach((key) => localStorage.removeItem(key));
    window.location.href = "/login";
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div className="border-b border-[#E5E5E5] pb-5">
        <h1 className="ci-page-title">Profile</h1>
        <p className="mt-1 text-[13px] text-[#737373]">The account you are signed in with.</p>
      </div>

      <section className="ci-panel">
        <div className="flex items-center gap-4">
          <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-lg border border-[#C7D8F8] bg-[#EAF0FD] text-lg font-semibold text-[#2554C7]">
            {name.slice(0, 2).toUpperCase()}
          </div>
          <div>
            <p className="text-lg font-semibold text-[#111111]">{name}</p>
            <p className="text-sm text-[#737373]">{email}</p>
          </div>
        </div>
        <div className="mt-5">
          <DetailRow label="Name" value={name} />
          <DetailRow label="Email" value={email} />
        </div>
        <p className="mt-4 text-xs leading-5 text-[#737373]">
          Applications are private to the account that scored them. The demo account is shared and reset on every demo sign-in, so do not enter real personal data there.
        </p>
        <button onClick={signOut} className="ci-button mt-5"><LogOut className="h-4 w-4" />Sign out</button>
      </section>
    </div>
  );
}
