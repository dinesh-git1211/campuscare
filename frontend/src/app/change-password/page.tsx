import { AuthCard } from "@/components/auth-card";
import { ChangePasswordForm } from "@/components/change-password-form";
import { SignOutButton } from "@/components/sign-out-button";
import { requireMe } from "@/lib/me";
import { landingPath } from "@/lib/routes";

// Used for the forced first-login change AND the password-recovery link.
// allowMustChange: this is the one page a flagged user may open.
export default async function ChangePasswordPage() {
  const me = await requireMe({ allowMustChange: true });
  return (
    <AuthCard
      title={me.must_change_password ? "Set a new password" : "Change your password"}
      description={
        me.must_change_password
          ? "You must choose a new password before you can continue."
          : "Choose a new password for your account."
      }
    >
      <div className="space-y-4">
        <ChangePasswordForm landing={landingPath(me.role)} />
        {me.must_change_password && (
          <div className="flex justify-center">
            <SignOutButton />
          </div>
        )}
      </div>
    </AuthCard>
  );
}
