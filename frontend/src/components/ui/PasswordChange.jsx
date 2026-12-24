import { useState } from "react";
import { PasswordInput } from "../../pages/Access";
import { useAuth } from "../../context/AuthContext";
import { authMessage } from "../../api/client";

export default function PasswordChange() {
  const { changePassword, user } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    if (next !== confirm) {
      setError("Passwords don’t match.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await changePassword(current, next);
    } catch (err) {
      setError(authMessage(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="mb-5">
      <summary className="cursor-pointer font-semibold">
        Change password
      </summary>
      <form className="mt-4 max-w-md space-y-4" onSubmit={submit}>
        <p className="text-sm">
          Choose 15 to 128 characters. Changing your password signs you out on
          all devices.
        </p>
        <input
          type="text"
          autoComplete="username"
          className="sr-only"
          readOnly
          value={user.email}
        />
        <PasswordInput
          id="current"
          label="Current password"
          value={current}
          change={setCurrent}
        />
        <PasswordInput
          id="new"
          label="New password"
          value={next}
          change={setNext}
          isNew
        />
        <PasswordInput
          id="confirm"
          label="Confirm new password"
          value={confirm}
          change={setConfirm}
          isNew
        />
        {error && (
          <p role="alert" className="text-red-400">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={busy}
          className="rounded-xl bg-violet-600 px-4 py-3 text-white"
        >
          Update password
        </button>
      </form>
    </details>
  );
}
