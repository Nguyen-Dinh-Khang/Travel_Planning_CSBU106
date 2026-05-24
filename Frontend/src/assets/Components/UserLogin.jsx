import { useState } from "react";
import { useUser } from '../Layouts/UserLayout'
import { useNavigate } from "react-router-dom";

const UserLogin = () => {
  const { login, register, loading } = useUser();
  const navigate = useNavigate();

  const [isLogin, setIsLogin] = useState(true);

  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  // 🔹 VALIDATE
  const validate = () => {
    if (!email.includes("@")) {
      alert("Email không hợp lệ");
      return false;
    }

    if (password.length < 6) {
      alert("Password phải >= 6 ký tự");
      return false;
    }

    if (!isLogin && username.trim().length < 3) {
      alert("Username phải >= 3 ký tự");
      return false;
    }

    return true;
  };

  // 🔹 SUBMIT
  const handleSubmit = async (e) => {
    e.preventDefault();
    console.log("SUBMIT");

    if (!validate()) return;
    console.log("BEFORE LOGIN");

    if (isLogin) {
      const success = await login(email, password);
      console.log("AFTER LOGIN", success);
      if (success) {
        navigate("/");
      }
    } else {
      const success = await register({
        email,
        username: username.trim(),
        password,
      });

      if (success) {
        alert("Đăng ký thành công!");
        setIsLogin(true);

        // reset form
        setUsername("");
        setEmail("");
        setPassword("");
      }
    }
  };

  return (
    <div className="login-container">
      <form onSubmit={handleSubmit}>
        <h2>{isLogin ? "Login" : "Register"}</h2>

        {/* USERNAME (chỉ khi register) */}
        {!isLogin && (
          <input
            type="text"
            placeholder="Username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
        )}

        <input
          type="email"
          placeholder="Email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />

        <input
          type="password"
          placeholder="Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />

        <button type="submit" disabled={loading}>
          {loading ? "Processing..." : isLogin ? "Login" : "Register"}
        </button>

        <p>
          {isLogin ? "Chưa có tài khoản?" : "Đã có tài khoản?"}
          <span
            style={{ color: "blue", cursor: "pointer", marginLeft: 5 }}
            onClick={() => setIsLogin(!isLogin)}
          >
            {isLogin ? "Đăng ký" : "Đăng nhập"}
          </span>
        </p>
      </form>
    </div>
  );
};

export default UserLogin;