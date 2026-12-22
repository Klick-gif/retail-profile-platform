"""Generate five fictional channel exports in an empty data directory."""
import csv
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "data"


def generate(directory=ROOT):
    tables = {
        "member_system": ["user_id,phone,member_no,gender,age,city,occupation,income_level,register_time,member_level,points,data_update_time".split(",")],
        "offline_store": ["order_id,user_id,phone,member_no,gender,age,city,store_id,order_time,amount,quantity,category,payment_method,coupon_used,is_return".split(",")],
        "online_mall": ["order_id,user_id,phone,platform_account,gender,age,city,occupation,income_level,order_time,amount,quantity,category,payment_method,coupon_used,is_return".split(",")],
        "service_records": ["record_id,user_id,phone,service_type,service_time,satisfaction".split(",")],
        "social_media": ["user_id,phone,platform_account,browse_count,collect_count,share_count,comment_count,last_active_time".split(",")],
    }
    directory.mkdir(exist_ok=True)
    if any((directory / f"{name}.csv").exists() for name in tables):
        raise SystemExit("已有业务文件，已停止生成以避免覆盖。")
    for i in range(1, 121):
        member, account = f"DEMO{i}", f"demo_account_{i}"
        person = ["男女"[i % 2], 20 + i % 45, ["上海", "北京", "杭州"][i % 3]]
        day = date(2026, 9, 15) - timedelta(days=i * 17 % 120)
        tables["member_system"].append([member, f"1380000{i:04d}", member, *person, "教师", "中", "2025-01-01", "普通会员", i * 12, "2026-09-15"])
        tables["social_media"].append([account, f"1380000{i:04d}", account, i * 4, i, i % 7, i % 5, day])
        if i % 3 == 0:
            tables["service_records"].append([f"R{i}", member, f"1380000{i:04d}", "咨询", day, 1 + i % 5])
        for j in range(2 + i % 9):
            order = [day - timedelta(days=j * 13), 19 + i * (j + 1), 1,
                     ["食品生鲜", "美妆个护", "家居用品"][(i+j) % 3], "微信支付",
                     "是否"[i % 2], "是" if (i+j) % 19 == 0 else "否"]
            if j % 2:
                tables["offline_store"].append([f"S{i}-{j}", member, f"1380000{i:04d}", member, *person, "SHOP01", *order])
            else:
                tables["online_mall"].append([f"O{i}-{j}", account, f"1380000{i:04d}", account, *person, "教师", "中", *order])
    for name, rows in tables.items():
        with (directory / f"{name}.csv").open("x", encoding="utf-8-sig", newline="") as stream:
            csv.writer(stream).writerows(rows)


if __name__ == "__main__":
    generate()
