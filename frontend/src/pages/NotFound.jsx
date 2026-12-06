import { Link } from "react-router-dom";

export default function NotFound() {
  const signedIn = Boolean(localStorage.getItem("token"));
  return (
    <main className="flex min-h-screen items-center justify-center bg-[#FFFCF7] px-6">
      <div className="max-w-md text-center">
        <p className="text-[12px] font-semibold uppercase tracking-[0.1em] text-[#2554C7]">404</p>
        <h1 className="mt-3 text-[26px] font-semibold text-[#111111]">That page does not exist</h1>
        <p className="mt-3 text-[14px] leading-6 text-[#525252]">The link may be old or mistyped.</p>
        <Link to={signedIn ? "/dashboard" : "/"} className="ci-button mt-6 inline-flex">
          {signedIn ? "Back to the dashboard" : "Back to the home page"}
        </Link>
      </div>
    </main>
  );
}
