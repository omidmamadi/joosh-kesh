import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { ShoppingBag, MapPin, FileText } from "lucide-react";
import { ordersApi, paymentsApi } from "../api/client";
import { useAuthStore }    from "../stores/authStore";
import { useCartStore }    from "../stores/cartStore";
import { toast }           from "../stores/toastStore";
import { Button }          from "../components/ui/Button";
import { Input }           from "../components/ui/Input";
import { EmptyState }      from "../components/ui/EmptyState";

export default function CheckoutPage() {
  const navigate   = useNavigate();
  const { user }   = useAuthStore();
  const { cart, fetchCart } = useCartStore();

  const [form, setForm] = useState({
    guest_name: "", guest_phone: "", table_number: "", note: "",
  });
  const [errors,  setErrors]  = useState({});
  const [loading, setLoading] = useState(false);

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  // Load cart if not already loaded
  useEffect(() => { if (!cart) fetchCart(); }, []);

  const items = cart?.items ?? [];
  const total = cart?.total_amount ?? 0;

  const validate = () => {
    const e = {};
    if (!user) {
      if (!form.guest_name.trim()) e.guest_name = "نام الزامی است";
      if (!/^09\d{9}$/.test(form.guest_phone)) e.guest_phone = "شماره موبایل معتبر وارد کنید";
    }
    if (form.table_number && (isNaN(form.table_number) || Number(form.table_number) < 1))
      e.table_number = "شماره میز معتبر وارد کنید";
    return e;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const errs = validate();
    if (Object.keys(errs).length) { setErrors(errs); return; }
    setErrors({});
    setLoading(true);
    try {
      const payload = {
        note: form.note,
        ...(form.table_number && { table_number: Number(form.table_number) }),
        ...(!user && { guest_name: form.guest_name, guest_phone: form.guest_phone }),
      };
      const order = await ordersApi.checkout(payload);
      await fetchCart(); // refresh (now empty)

      // Ask our backend to start a Zarinpal payment for this order, then
      // send the browser to the gateway URL it returns. We navigate the
      // whole page (not react-router) because Zarinpal is an external site.
      const { payment_url } = await paymentsApi.request(order.id);
      window.location.href = payment_url;
    } catch (err) {
      if (err.status === 400 && err.data?.items) {
        toast.error("بعضی آیتم‌ها ناموجود شده‌اند. سبد خرید به‌روز شد.");
        await fetchCart();
        navigate("/");
      } else {
        toast.error(err.message || "خطا در ثبت سفارش");
      }
    } finally {
      setLoading(false);
    }
  };

  if (items.length === 0 && cart) {
    return (
      <div className="max-w-2xl mx-auto px-4 py-12">
        <EmptyState
          icon="cart"
          title="سبد خرید خالی است"
          description="برای ثبت سفارش ابتدا آیتم‌هایی به سبد اضافه کنید"
          action={<Button onClick={() => navigate("/")}>بازگشت به منو</Button>}
        />
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto px-4 py-8">
      <h1 className="text-xl font-bold text-gray-900 dark:text-white mb-6">تکمیل سفارش</h1>

      <div className="grid gap-6 lg:grid-cols-5">
        {/* Form */}
        <form onSubmit={handleSubmit} className="lg:col-span-3 space-y-4">
          {/* Guest fields */}
          {!user && (
            <div className="p-4 rounded-2xl border border-stone-200 dark:border-gray-800 space-y-4">
              <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300 flex items-center gap-2">
                <ShoppingBag className="w-4 h-4" /> اطلاعات مشتری
              </h2>
              <Input label="نام و نام خانوادگی" value={form.guest_name} onChange={set("guest_name")} error={errors.guest_name} placeholder="علی رضایی" />
              <Input label="شماره موبایل" type="tel" inputMode="numeric" value={form.guest_phone} onChange={set("guest_phone")} error={errors.guest_phone} placeholder="۰۹۱۲۱۲۳۴۵۶۷" />
            </div>
          )}

          {/* Authenticated user info */}
          {user && (
            <div className="p-4 rounded-2xl bg-primary-50 dark:bg-primary-900/20 border border-primary-200 dark:border-primary-800">
              <p className="text-sm text-primary-700 dark:text-primary-300">
                سفارش به نام <strong>{user.full_name}</strong> ثبت می‌شود
              </p>
            </div>
          )}

          {/* Table number */}
          <div className="p-4 rounded-2xl border border-stone-200 dark:border-gray-800 space-y-4">
            <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300 flex items-center gap-2">
              <MapPin className="w-4 h-4" /> جزئیات سفارش
            </h2>
            <Input label="شماره میز (اختیاری)" type="number" inputMode="numeric" min="1"
              value={form.table_number} onChange={set("table_number")} error={errors.table_number} placeholder="مثلاً ۵" />
          </div>

          {/* Note */}
          <div className="p-4 rounded-2xl border border-stone-200 dark:border-gray-800 space-y-2">
            <label className="text-sm font-semibold text-gray-700 dark:text-gray-300 flex items-center gap-2">
              <FileText className="w-4 h-4" /> یادداشت سفارش (اختیاری)
            </label>
            <textarea
              value={form.note}
              onChange={set("note")}
              rows={3}
              placeholder="هرگونه توضیح اضافه..."
              className="w-full rounded-xl border border-stone-200 dark:border-gray-700 bg-white dark:bg-gray-900 px-4 py-2.5 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-primary-500"
            />
          </div>

          <Button type="submit" className="w-full" size="lg" isLoading={loading}>
            ثبت سفارش — {total.toLocaleString("fa-IR")} تومان
          </Button>
        </form>

        {/* Order summary */}
        <div className="lg:col-span-2">
          <div className="sticky top-20 rounded-2xl border border-stone-200 dark:border-gray-800 bg-white dark:bg-gray-900 overflow-hidden">
            <div className="px-4 py-3 bg-stone-50 dark:bg-gray-800 border-b border-stone-200 dark:border-gray-700">
              <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300">خلاصه سفارش</h2>
            </div>
            <div className="p-4 space-y-3">
              {items.map((item) => (
                <div key={item.id} className="flex justify-between text-sm">
                  <span className="text-gray-600 dark:text-gray-400">
                    {item.item_name}
                    {item.size_name && ` (${item.size_name})`}
                    <span className="text-gray-400 dark:text-gray-500"> ×{item.quantity}</span>
                  </span>
                  <span className="text-gray-900 dark:text-white font-medium">
                    {(item.subtotal ?? 0).toLocaleString("fa-IR")}
                  </span>
                </div>
              ))}
              <div className="pt-3 border-t border-stone-200 dark:border-gray-700 flex justify-between font-semibold">
                <span className="text-gray-900 dark:text-white">جمع کل</span>
                <span className="text-primary-600 dark:text-primary-400">
                  {total.toLocaleString("fa-IR")} تومان
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
