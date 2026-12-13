"""Собирает training/exam.jsonl: 30 SQL-задач для экзамена Viggo и проверяет каждую в SQLite.

Для каждой задачи: эталон выполняется и даёт непустой результат; alt — другие верные решения,
они должны совпасть с эталоном; trap — типичные ошибки, они должны дать ДРУГОЙ результат
(значит, данные в задаче различают верный и неверный ответ).

    python training/build_exam.py training training/exam.jsonl
"""
import json
import sys

sys.path.insert(0, sys.argv[1])  # папка training репозитория
from eval_sql import run, same_result  # noqa: E402

# ---------- таблицы ----------
T = {
    "students": """CREATE TABLE students(id INTEGER PRIMARY KEY, name TEXT, age INTEGER, city TEXT, group_id INTEGER);
INSERT INTO students VALUES (1,'Али',17,'Душанбе',1),(2,'Мадина',19,'Худжанд',1),(3,'Рустам',18,'Душанбе',2),(4,'Нигина',20,'Бохтар',2),(5,'Фарход',16,'Душанбе',1),(6,'Зарина',22,'Худжанд',3),(7,'Сино',18,'Куляб',NULL),(8,'Парвина',21,'Душанбе',3),(9,'Далер',19,'Худжанд',NULL),(10,'Шахло',15,'Бохтар',2);""",
    "groups": """CREATE TABLE groups(id INTEGER PRIMARY KEY, title TEXT, teacher_id INTEGER);
INSERT INTO groups VALUES (1,'ИТ-1',1),(2,'ИТ-2',2),(3,'ДИЗ-1',1),(4,'ЭК-1',3);""",
    "teachers": """CREATE TABLE teachers(id INTEGER PRIMARY KEY, name TEXT, subject TEXT);
INSERT INTO teachers VALUES (1,'Каримов','Математика'),(2,'Саидова','Информатика'),(3,'Назаров','Экономика');""",
    "grades": """CREATE TABLE grades(id INTEGER PRIMARY KEY, student_id INTEGER, subject TEXT, score INTEGER);
INSERT INTO grades VALUES (1,1,'Математика',90),(2,1,'Информатика',85),(3,1,'История',70),(4,2,'Математика',75),(5,2,'Информатика',95),(6,3,'Математика',60),(7,3,'История',50),(8,4,'Математика',88),(9,4,'Информатика',92),(10,4,'История',71),(11,5,'Информатика',70),(12,6,'Математика',100),(13,6,'История',80),(14,8,'Математика',55),(15,8,'Информатика',78),(16,8,'История',62),(17,9,'Математика',82),(18,9,'Информатика',85);""",
    "customers": """CREATE TABLE customers(id INTEGER PRIMARY KEY, name TEXT, city TEXT);
INSERT INTO customers VALUES (1,'Фируза','Душанбе'),(2,'Бехруз','Худжанд'),(3,'Манижа','Душанбе'),(4,'Умед','Куляб');""",
    "products": """CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT, category TEXT, price INTEGER, stock INTEGER);
INSERT INTO products VALUES (1,'Чай зелёный','Напитки',12,40),(2,'Чай чёрный','Напитки',10,25),(3,'Сок яблочный','Напитки',8,30),(4,'Шоколад','Сладости',15,50),(5,'Пахлава','Сладости',30,10),(6,'Рис','Крупы',9,100),(7,'Мёд','Сладости',55,5),(8,'Кофе молотый','Напитки',60,8),(9,'Холодный чай','Напитки',11,20),(10,'Гречка','Крупы',14,0);""",
    "orders": """CREATE TABLE orders(id INTEGER PRIMARY KEY, customer_id INTEGER, order_date TEXT, status TEXT);
INSERT INTO orders VALUES (1,1,'2026-11-03','доставлен'),(2,1,'2026-11-20','доставлен'),(3,2,'2026-11-25','отменён'),(4,3,'2026-12-01','доставлен'),(5,2,'2026-12-05','доставлен'),(6,1,'2026-12-10','в пути');""",
    "order_items": """CREATE TABLE order_items(order_id INTEGER, product_id INTEGER, qty INTEGER);
INSERT INTO order_items VALUES (1,1,2),(1,4,3),(2,8,1),(2,6,5),(3,5,2),(4,1,1),(4,7,1),(4,3,4),(5,2,3),(5,4,2),(6,5,1),(6,1,2);""",
    "books": """CREATE TABLE books(id INTEGER PRIMARY KEY, title TEXT, author TEXT, year INTEGER, genre TEXT, pages INTEGER);
INSERT INTO books VALUES (1,'Звёзды над Памиром','Каримова',2015,'Роман',320),(2,'Дорога в Хорог','Каримова',2018,'Роман',280),(3,'Сады Самарканда','Каримова',1998,'Роман',410),(4,'Тайна старого моста','Каримова',2021,'Детектив',250),(5,'Основы Python','Рахимов',2000,'Учебник',500),(6,'SQL для начинающих','Рахимов',2022,'Учебник',300),(7,'Алгоритмы','Рахимов',1999,'Учебник',600),(8,'Убийство в поезде','Ли',1997,'Детектив',230),(9,'Последний свидетель','Ли',2012,'Детектив',270),(10,'Сказки гор','Смит',1985,'Сказки',120),(11,'Ночной город','Орлова',2019,'Роман',360);""",
    "readers": """CREATE TABLE readers(id INTEGER PRIMARY KEY, name TEXT);
INSERT INTO readers VALUES (1,'Самира'),(2,'Тимур'),(3,'Ойша');""",
    "loans": """CREATE TABLE loans(id INTEGER PRIMARY KEY, book_id INTEGER, reader_id INTEGER, taken TEXT, returned TEXT);
INSERT INTO loans VALUES (1,1,1,'2026-11-01','2026-11-15'),(2,5,2,'2026-11-10',NULL),(3,8,1,'2026-12-01',NULL),(4,2,3,'2026-12-03','2026-12-09'),(5,6,3,'2026-12-05',NULL);""",
}

# (тема, уровень, таблицы, вопрос, эталон, [другие верные], [типичные ошибки])
TASKS = [
    ("SELECT, WHERE", "Лёгкий", ["students"],
     "Выведи имена студентов из города Душанбе.",
     "SELECT name FROM students WHERE city = 'Душанбе'",
     [], ["SELECT name FROM students WHERE city = 'Худжанд'"]),
    ("WHERE, сравнение", "Лёгкий", ["students"],
     "Выведи имя и возраст студентов старше 19 лет (ровно 19 лет не подходит).",
     "SELECT name, age FROM students WHERE age > 19",
     ["SELECT name, age FROM students WHERE NOT age <= 19"], ["SELECT name, age FROM students WHERE age >= 19"]),
    ("ORDER BY", "Лёгкий", ["students"],
     "Выведи имя и возраст всех студентов от самого старшего к самому младшему. При одинаковом возрасте — по имени в алфавитном порядке.",
     "SELECT name, age FROM students ORDER BY age DESC, name",
     [], ["SELECT name, age FROM students ORDER BY age DESC", "SELECT name, age FROM students ORDER BY age, name"]),
    ("ORDER BY, LIMIT", "Лёгкий", ["students"],
     "Выведи имена трёх самых младших студентов, от младшего к старшему.",
     "SELECT name FROM students ORDER BY age LIMIT 3",
     [], ["SELECT name FROM students ORDER BY age DESC LIMIT 3"]),
    ("NULL", "Средний", ["students"],
     "Выведи имена студентов, которых ещё не записали ни в одну группу (group_id пустой).",
     "SELECT name FROM students WHERE group_id IS NULL",
     [], ["SELECT name FROM students WHERE group_id = NULL"]),
    ("BETWEEN, COUNT", "Лёгкий", ["grades"],
     "Сколько оценок от 70 до 85 баллов включительно? Выведи одно число.",
     "SELECT COUNT(*) FROM grades WHERE score BETWEEN 70 AND 85",
     ["SELECT COUNT(*) FROM grades WHERE score >= 70 AND score <= 85"],
     ["SELECT COUNT(*) FROM grades WHERE score > 70 AND score < 85"]),
    ("MAX, MIN", "Лёгкий", ["grades"],
     "Найди самый высокий и самый низкий балл по предмету «Математика». Выведи два числа: сначала максимум, потом минимум.",
     "SELECT MAX(score), MIN(score) FROM grades WHERE subject = 'Математика'",
     [], ["SELECT MAX(score), MIN(score) FROM grades"]),
    ("GROUP BY", "Средний", ["students"],
     "Сколько студентов живёт в каждом городе? Выведи город и количество студентов.",
     "SELECT city, COUNT(*) FROM students GROUP BY city",
     [], ["SELECT city, COUNT(DISTINCT group_id) FROM students GROUP BY city"]),
    ("JOIN, GROUP BY, AVG", "Средний", ["students", "grades"],
     "Выведи имя каждого студента, у которого есть оценки, и его средний балл, округлённый до 1 знака после запятой.",
     "SELECT s.name, ROUND(AVG(g.score), 1) FROM students s JOIN grades g ON g.student_id = s.id GROUP BY s.id, s.name",
     ["SELECT s.name, ROUND(AVG(g.score), 1) FROM grades g JOIN students s ON s.id = g.student_id GROUP BY s.name"],
     ["SELECT s.name, AVG(g.score) FROM students s JOIN grades g ON g.student_id = s.id GROUP BY s.id"]),
    ("GROUP BY, HAVING", "Средний", ["students"],
     "Выведи города, в которых живёт больше двух студентов.",
     "SELECT city FROM students GROUP BY city HAVING COUNT(*) > 2",
     [], ["SELECT city FROM students GROUP BY city HAVING COUNT(*) >= 2"]),
    ("HAVING, AVG", "Средний", ["grades"],
     "Выведи предметы, у которых средний балл ниже 75.",
     "SELECT subject FROM grades GROUP BY subject HAVING AVG(score) < 75",
     [], ["SELECT subject FROM grades GROUP BY subject HAVING AVG(score) < 80",
          "SELECT DISTINCT subject FROM grades WHERE score < 75"]),
    ("JOIN", "Средний", ["students", "groups"],
     "Выведи имя каждого студента и название его группы. Студентов без группы не выводи.",
     "SELECT s.name, g.title FROM students s JOIN groups g ON g.id = s.group_id",
     [], ["SELECT s.name, g.title FROM students s LEFT JOIN groups g ON g.id = s.group_id"]),
    ("LEFT JOIN, COUNT", "Сложный", ["students", "groups"],
     "Выведи название каждой группы и сколько в ней студентов. Группы без студентов тоже покажи, с числом 0.",
     "SELECT g.title, COUNT(s.id) FROM groups g LEFT JOIN students s ON s.group_id = g.id GROUP BY g.id, g.title",
     [], ["SELECT g.title, COUNT(*) FROM groups g LEFT JOIN students s ON s.group_id = g.id GROUP BY g.id",
          "SELECT g.title, COUNT(s.id) FROM groups g JOIN students s ON s.group_id = g.id GROUP BY g.id"]),
    ("JOIN трёх таблиц", "Сложный", ["students", "groups", "teachers"],
     "Выведи имя студента и имя преподавателя, который ведёт его группу. Студентов без группы не выводи.",
     "SELECT s.name, t.name FROM students s JOIN groups g ON g.id = s.group_id JOIN teachers t ON t.id = g.teacher_id",
     [], ["SELECT s.name, t.name FROM students s JOIN teachers t ON t.id = s.group_id"]),
    ("Подзапрос", "Сложный", ["students"],
     "Выведи имена студентов, которые старше среднего возраста всех студентов.",
     "SELECT name FROM students WHERE age > (SELECT AVG(age) FROM students)",
     [], ["SELECT name FROM students WHERE age >= 18"]),
    ("NOT EXISTS", "Сложный", ["students", "grades"],
     "Выведи имена студентов, у которых нет ни одной оценки.",
     "SELECT name FROM students s WHERE NOT EXISTS (SELECT 1 FROM grades g WHERE g.student_id = s.id)",
     ["SELECT name FROM students WHERE id NOT IN (SELECT student_id FROM grades)",
      "SELECT s.name FROM students s LEFT JOIN grades g ON g.student_id = s.id WHERE g.id IS NULL"],
     ["SELECT s.name FROM students s JOIN grades g ON g.student_id = s.id WHERE g.score IS NULL"]),
    ("DISTINCT", "Лёгкий", ["products"],
     "Выведи список категорий товаров без повторов.",
     "SELECT DISTINCT category FROM products",
     ["SELECT category FROM products GROUP BY category"], ["SELECT category FROM products"]),
    ("LIKE", "Лёгкий", ["products"],
     "Выведи названия товаров, которые начинаются со слова «Чай».",
     "SELECT name FROM products WHERE name LIKE 'Чай%'",
     ["SELECT name FROM products WHERE substr(name, 1, 3) = 'Чай'"], ["SELECT name FROM products WHERE name LIKE '%чай%'"]),
    ("IN", "Лёгкий", ["products"],
     "Выведи название и цену товаров из категорий «Напитки» и «Сладости».",
     "SELECT name, price FROM products WHERE category IN ('Напитки', 'Сладости')",
     ["SELECT name, price FROM products WHERE category = 'Напитки' OR category = 'Сладости'"],
     ["SELECT name, price FROM products WHERE category = 'Напитки'"]),
    ("Вычисляемый столбец", "Лёгкий", ["products"],
     "Для товаров дороже 20 выведи название и стоимость всего запаса на складе (цена × количество на складе).",
     "SELECT name, price * stock FROM products WHERE price > 20",
     [], ["SELECT name, price FROM products WHERE price > 20"]),
    ("JOIN, GROUP BY, SUM", "Средний", ["products", "orders", "order_items"],
     "Сколько единиц товара заказали в каждой категории? Отменённые заказы (статус «отменён») не учитывай. Выведи категорию и количество единиц.",
     "SELECT p.category, SUM(i.qty) FROM order_items i JOIN products p ON p.id = i.product_id JOIN orders o ON o.id = i.order_id WHERE o.status <> 'отменён' GROUP BY p.category",
     [], ["SELECT p.category, SUM(i.qty) FROM order_items i JOIN products p ON p.id = i.product_id GROUP BY p.category",
          "SELECT p.category, COUNT(*) FROM order_items i JOIN products p ON p.id = i.product_id JOIN orders o ON o.id = i.order_id WHERE o.status <> 'отменён' GROUP BY p.category"]),
    ("JOIN, SUM, ORDER BY", "Сложный", ["customers", "products", "orders", "order_items"],
     "Выведи имя клиента и общую сумму его заказов со статусом «доставлен» (цена × количество), от большей суммы к меньшей.",
     "SELECT c.name, SUM(p.price * i.qty) AS total FROM customers c JOIN orders o ON o.customer_id = c.id JOIN order_items i ON i.order_id = o.id JOIN products p ON p.id = i.product_id WHERE o.status = 'доставлен' GROUP BY c.id, c.name ORDER BY total DESC",
     [], ["SELECT c.name, SUM(p.price * i.qty) AS total FROM customers c JOIN orders o ON o.customer_id = c.id JOIN order_items i ON i.order_id = o.id JOIN products p ON p.id = i.product_id GROUP BY c.id ORDER BY total DESC"]),
    ("HAVING, COUNT", "Средний", ["customers", "orders"],
     "Выведи имена клиентов, которые сделали не меньше двух заказов (любого статуса).",
     "SELECT c.name FROM customers c JOIN orders o ON o.customer_id = c.id GROUP BY c.id, c.name HAVING COUNT(*) >= 2",
     [], ["SELECT c.name FROM customers c JOIN orders o ON o.customer_id = c.id GROUP BY c.id HAVING COUNT(*) > 2"]),
    ("LEFT JOIN, IS NULL", "Средний", ["products", "order_items"],
     "Выведи названия товаров, которые ни разу не заказывали.",
     "SELECT p.name FROM products p LEFT JOIN order_items i ON i.product_id = p.id WHERE i.product_id IS NULL",
     ["SELECT name FROM products WHERE id NOT IN (SELECT product_id FROM order_items)"],
     ["SELECT name FROM products WHERE stock = 0"]),
    ("Коррелированный подзапрос", "Сложный", ["products"],
     "Для каждой категории выведи категорию, название и цену самого дорогого товара в ней.",
     "SELECT category, name, price FROM products p WHERE price = (SELECT MAX(price) FROM products WHERE category = p.category)",
     ["SELECT category, name, MAX(price) FROM products GROUP BY category"],
     ["SELECT category, name, price FROM products WHERE price = (SELECT MAX(price) FROM products)"]),
    ("CASE", "Средний", ["products"],
     "Для каждого товара выведи название и ценовую группу: «дешёвый», если цена меньше 10; «средний», если от 10 до 50 включительно; «дорогой», если больше 50.",
     "SELECT name, CASE WHEN price < 10 THEN 'дешёвый' WHEN price <= 50 THEN 'средний' ELSE 'дорогой' END FROM products",
     [], ["SELECT name, CASE WHEN price <= 10 THEN 'дешёвый' WHEN price <= 50 THEN 'средний' ELSE 'дорогой' END FROM products"]),
    ("Даты", "Средний", ["orders"],
     "Сколько заказов сделано в ноябре 2026 года? Выведи одно число.",
     "SELECT COUNT(*) FROM orders WHERE order_date BETWEEN '2026-11-01' AND '2026-11-30'",
     ["SELECT COUNT(*) FROM orders WHERE strftime('%Y-%m', order_date) = '2026-11'",
      "SELECT COUNT(*) FROM orders WHERE order_date LIKE '2026-11%'"],
     ["SELECT COUNT(*) FROM orders WHERE order_date BETWEEN '2026-11-01' AND '2026-12-01'"]),
    ("JOIN, NULL", "Средний", ["books", "readers", "loans"],
     "Выведи название книги и имя читателя для всех книг, которые сейчас на руках (книгу ещё не вернули: returned пустой).",
     "SELECT b.title, r.name FROM loans l JOIN books b ON b.id = l.book_id JOIN readers r ON r.id = l.reader_id WHERE l.returned IS NULL",
     [], ["SELECT b.title, r.name FROM loans l JOIN books b ON b.id = l.book_id JOIN readers r ON r.id = l.reader_id WHERE l.returned IS NOT NULL"]),
    ("GROUP BY, HAVING, ORDER BY", "Средний", ["books"],
     "Выведи автора и число его книг только для авторов, у которых больше одной книги, по убыванию числа книг.",
     "SELECT author, COUNT(*) AS cnt FROM books GROUP BY author HAVING COUNT(*) > 1 ORDER BY cnt DESC",
     [], ["SELECT author, COUNT(*) AS cnt FROM books GROUP BY author ORDER BY cnt DESC",
          "SELECT author, COUNT(*) AS cnt FROM books GROUP BY author HAVING COUNT(*) > 1 ORDER BY cnt"]),
    ("WHERE, GROUP BY, HAVING", "Сложный", ["books"],
     "Среди книг, изданных после 2000 года (2000 не входит), найди жанры, где таких книг не меньше двух. Выведи жанр и среднее число страниц, округлённое до целого.",
     "SELECT genre, ROUND(AVG(pages)) FROM books WHERE year > 2000 GROUP BY genre HAVING COUNT(*) >= 2",
     [], ["SELECT genre, ROUND(AVG(pages)) FROM books WHERE year >= 2000 GROUP BY genre HAVING COUNT(*) >= 2",
          "SELECT genre, ROUND(AVG(pages)) FROM books WHERE year > 2000 GROUP BY genre HAVING COUNT(*) > 2"]),
]


def main():
    out, problems = [], []
    for n, (topic, level, tables, q, ans, alts, traps) in enumerate(TASKS, 1):
        schema = "\n".join(T[t] for t in tables)
        exp = run(schema, ans)
        if not exp:
            problems.append(f"{n}: пустой результат эталона")
        for a in alts:
            if not same_result(ans, run(schema, a), exp):
                problems.append(f"{n}: другое верное решение не совпало: {a}")
        for w in traps:
            try:
                got = run(schema, w)
            except Exception:
                continue
            if same_result(ans, got, exp):
                problems.append(f"{n}: ошибка не отличается от эталона: {w}")
        out.append({"id": f"exam{n:02d}", "topic": topic, "level": level, "question": q,
                    "schema": schema, "answer_sql": ans})
        print(f"{n:2d} [{level}] {topic}: {len(exp)} строк, проверок {1 + len(alts) + len(traps)}")
    print(f"\nЗадач: {len(out)}. Проблем: {len(problems)}")
    for p in problems:
        print("  ", p)
    if problems:
        sys.exit(1)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        for t in out:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
